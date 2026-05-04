"""Tenant-scoped SSO (OIDC) endpoints.

Per-tenant OIDC config is stored on `Tenant.sso_config` (JSONB). Owner sets
the issuer/client_id/client_secret, then any user with email matching the
verified IdP email can sign in via /v1/sso/{slug}/login → /v1/sso/callback.
"""
from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urlencode
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import (
    get_current_tenant_id,
    get_platform_session,
)
from app.core.config import settings
from app.core.rbac import require_role
from app.core.security import create_access_token
from app.models.platform import Tenant, TenantMembership, User
from app.services.audit import record as audit_record
from app.services.oidc import (
    OIDCConfig,
    build_authorize_url,
    decode_id_token_payload,
    discover,
    exchange_code,
    fetch_userinfo,
    make_state,
    parse_state,
)

logger = structlog.get_logger()
router = APIRouter()


class SSOConfigIn(BaseModel):
    issuer: HttpUrl
    client_id: str
    client_secret: str
    enabled: bool = True


class SSOConfigOut(BaseModel):
    issuer: str | None
    client_id: str | None
    enabled: bool


def _redirect_uri() -> str:
    base = (settings.APP_PUBLIC_URL or "").rstrip("/")
    if not base:
        return "/api/v1/sso/callback"
    return f"{base}/api/v1/sso/callback"


def _build_config(tenant: Tenant) -> OIDCConfig | None:
    cfg = tenant.sso_config or {}
    if not cfg.get("enabled"):
        return None
    if not (cfg.get("issuer") and cfg.get("client_id") and cfg.get("client_secret")):
        return None
    return OIDCConfig(
        issuer=cfg["issuer"],
        client_id=cfg["client_id"],
        client_secret=cfg["client_secret"],
        redirect_uri=_redirect_uri(),
    )


@router.get(
    "/sso/config",
    response_model=SSOConfigOut,
    dependencies=[require_role("admin")],
)
async def get_sso_config(
    tenant_id: UUID = Depends(get_current_tenant_id),
    plat: AsyncSession = Depends(get_platform_session),
):
    tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
    cfg = tenant.sso_config or {}
    return SSOConfigOut(
        issuer=cfg.get("issuer"),
        client_id=cfg.get("client_id"),
        enabled=bool(cfg.get("enabled")),
    )


@router.put(
    "/sso/config",
    response_model=SSOConfigOut,
    dependencies=[require_role("owner")],
)
async def put_sso_config(
    payload: SSOConfigIn,
    tenant_id: UUID = Depends(get_current_tenant_id),
    plat: AsyncSession = Depends(get_platform_session),
):
    tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
    tenant.sso_config = {
        "issuer": str(payload.issuer).rstrip("/"),
        "client_id": payload.client_id,
        "client_secret": payload.client_secret,
        "enabled": payload.enabled,
    }
    await plat.flush()

    await audit_record(
        tenant_schema=tenant.schema_name,
        actor_id=None,
        action="sso.config_updated",
        resource_type="tenant",
        resource_id=str(tenant_id),
        payload={"issuer": tenant.sso_config["issuer"], "enabled": payload.enabled},
    )
    return SSOConfigOut(
        issuer=tenant.sso_config["issuer"],
        client_id=tenant.sso_config["client_id"],
        enabled=tenant.sso_config["enabled"],
    )


@router.get("/sso/{slug}/login")
async def sso_login(
    slug: str,
    plat: AsyncSession = Depends(get_platform_session),
):
    tenant = await plat.scalar(select(Tenant).where(Tenant.slug == slug))
    if not tenant:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown company")
    cfg = _build_config(tenant)
    if not cfg:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "SSO not configured for this company"
        )
    endpoints = await discover(cfg.issuer)
    state = make_state(slug)
    url = build_authorize_url(endpoints, cfg, state)
    return RedirectResponse(url=url)


@router.get("/sso/callback")
async def sso_callback(
    request: Request,
    code: str = Query(...),
    state: str = Query(...),
    plat: AsyncSession = Depends(get_platform_session),
):
    try:
        slug, _nonce = parse_state(state)
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid state")

    tenant = await plat.scalar(select(Tenant).where(Tenant.slug == slug))
    if not tenant:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown company")
    cfg = _build_config(tenant)
    if not cfg:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "SSO not configured")

    endpoints = await discover(cfg.issuer)
    try:
        token_data = await exchange_code(endpoints, cfg, code)
    except Exception as exc:
        logger.warning("oidc_exchange_failed", error=str(exc))
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "OIDC exchange failed")

    claims = decode_id_token_payload(token_data.get("id_token", ""))
    if not claims and token_data.get("access_token"):
        claims = await fetch_userinfo(endpoints, token_data["access_token"])
    email = (claims.get("email") or "").lower()
    if not email:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No email in IdP response")

    user = await plat.scalar(select(User).where(User.email == email))
    if not user:
        # Auto-provision a member-level user for the tenant.
        user = User(
            email=email,
            full_name=claims.get("name") or email.split("@", 1)[0],
            hashed_password="!sso",  # disabled local password
        )
        plat.add(user)
        await plat.flush()

    membership = await plat.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant.id,
            TenantMembership.user_id == user.id,
        )
    )
    if not membership:
        membership = TenantMembership(
            tenant_id=tenant.id, user_id=user.id, role="member"
        )
        plat.add(membership)
        await plat.flush()

    user.last_login_at = datetime.now(UTC)

    token = create_access_token(
        user_id=str(user.id),
        tenant_id=str(tenant.id),
        roles=[membership.role],
        extra={"slug": tenant.slug, "sso": True},
    )

    await audit_record(
        tenant_schema=tenant.schema_name,
        actor_id=user.id,
        action="sso.login",
        resource_type="user",
        resource_id=str(user.id),
        payload={"email": email, "issuer": cfg.issuer},
    )

    web = (settings.WEB_PUBLIC_URL or "").rstrip("/")
    if web:
        params = urlencode({"token": token, "tenant": tenant.slug})
        return RedirectResponse(url=f"{web}/login/sso?{params}")
    return {"access_token": token, "tenant_slug": tenant.slug}
