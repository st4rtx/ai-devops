"""Auth service: registration of company + login."""
from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.models.platform import Tenant, TenantMembership, User
from app.provisioning.k8s import ensure_namespace, namespace_for
from app.provisioning.storage import bucket_name_for, ensure_bucket
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.services.tenant_provisioning import create_tenant_schema, schema_name_for

logger = structlog.get_logger()


class AuthError(Exception):
    pass


async def register_company(session: AsyncSession, data: RegisterRequest) -> TokenResponse:
    """Create a new tenant + first admin user atomically."""
    # Slug uniqueness
    existing = await session.scalar(select(Tenant).where(Tenant.slug == data.company_slug))
    if existing:
        raise AuthError("Company slug already taken")

    existing_user = await session.scalar(select(User).where(User.email == data.email))
    if existing_user:
        raise AuthError("Email already registered")

    schema = schema_name_for(data.company_slug)
    ns = namespace_for(data.company_slug)
    bucket = bucket_name_for(data.company_slug)

    tenant = Tenant(
        name=data.company_name,
        slug=data.company_slug,
        schema_name=schema,
        namespace=ns,
        bucket=bucket,
    )
    user = User(
        email=data.email,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
    )
    session.add_all([tenant, user])
    await session.flush()

    membership = TenantMembership(tenant_id=tenant.id, user_id=user.id, role="owner")
    session.add(membership)
    await session.flush()

    # Provision schema in same transaction so a failure rolls everything back.
    await create_tenant_schema(session, schema)
    # Storage + K8s are best-effort; failures are logged but don't abort signup.
    try:
        ensure_bucket(data.company_slug)
    except Exception as exc:  # noqa: BLE001
        logger.warning("bucket_provision_skipped", error=str(exc))
    try:
        ensure_namespace(data.company_slug)
    except Exception as exc:  # noqa: BLE001
        logger.warning("namespace_provision_skipped", error=str(exc))

    logger.info("tenant_registered", tenant_id=str(tenant.id), slug=tenant.slug)

    token = create_access_token(
        user_id=str(user.id),
        tenant_id=str(tenant.id),
        roles=["owner"],
        extra={"slug": tenant.slug},
    )
    return TokenResponse(access_token=token, tenant_id=tenant.id, tenant_slug=tenant.slug)


async def login(session: AsyncSession, data: LoginRequest) -> TokenResponse:
    user: User | None = await session.scalar(select(User).where(User.email == data.email))
    if not user or not verify_password(data.password, user.hashed_password):
        raise AuthError("Invalid credentials")
    if not user.is_active:
        raise AuthError("User disabled")

    # Resolve tenant: explicit slug if provided, otherwise first membership.
    membership: TenantMembership | None
    if data.tenant_slug:
        stmt = (
            select(TenantMembership)
            .join(Tenant, Tenant.id == TenantMembership.tenant_id)
            .where(TenantMembership.user_id == user.id, Tenant.slug == data.tenant_slug)
        )
        membership = await session.scalar(stmt)
    else:
        stmt = (
            select(TenantMembership)
            .where(TenantMembership.user_id == user.id)
            .limit(1)
        )
        membership = await session.scalar(stmt)

    tenant_id: UUID | None = None
    tenant_slug: str | None = None
    roles: list[str] = []
    if membership:
        tenant_id = membership.tenant_id
        roles = [membership.role]
        tenant = await session.get(Tenant, tenant_id)
        tenant_slug = tenant.slug if tenant else None

    user.last_login_at = datetime.now(UTC)
    await session.flush()

    token = create_access_token(
        user_id=str(user.id),
        tenant_id=str(tenant_id) if tenant_id else None,
        roles=roles,
        extra={"slug": tenant_slug} if tenant_slug else None,
    )
    return TokenResponse(access_token=token, tenant_id=tenant_id, tenant_slug=tenant_slug)
