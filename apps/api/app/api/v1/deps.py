"""Common FastAPI dependencies."""
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import session_scope
from app.models.platform import Tenant
from app.services.tenant_provisioning import schema_name_for


async def get_platform_session() -> AsyncIterator[AsyncSession]:
    async with session_scope(tenant_schema=None) as session:
        yield session


async def get_current_user_id(request: Request) -> UUID:
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required")
    return UUID(user_id)


async def get_current_tenant_id(request: Request) -> UUID:
    tenant_id = getattr(request.state, "tenant_id", None)
    if not tenant_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No tenant context")
    return UUID(tenant_id)


async def get_tenant_session(
    request: Request,
    tenant_id: UUID = Depends(get_current_tenant_id),
) -> AsyncIterator[AsyncSession]:
    """Resolve schema from tenant_id and yield a session scoped to it."""
    # Resolve once per request — cache on request.state.
    schema = getattr(request.state, "tenant_schema", None)
    if not schema:
        async with session_scope(tenant_schema=None) as plat:
            tenant = await plat.get(Tenant, tenant_id)
            if not tenant:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
            schema = tenant.schema_name
            request.state.tenant_schema = schema
    async with session_scope(tenant_schema=schema) as session:
        yield session
