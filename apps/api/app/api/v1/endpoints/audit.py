"""Audit log endpoints (read-only)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_tenant_session
from app.core.rbac import require_role
from app.models.tenant import AuditLog

logger = structlog.get_logger()
router = APIRouter()


class AuditLogOut(BaseModel):
    id: UUID
    actor_id: UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    payload: dict
    created_at: datetime

    class Config:
        from_attributes = True


@router.get(
    "/audit",
    response_model=list[AuditLogOut],
    dependencies=[require_role("admin")],
)
async def list_audit(
    action: str | None = Query(None),
    resource_type: str | None = Query(None),
    actor_id: UUID | None = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    session: AsyncSession = Depends(get_tenant_session),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    rows = await session.scalars(stmt)
    return list(rows)


@router.get(
    "/audit/{log_id}",
    response_model=AuditLogOut,
    dependencies=[require_role("admin")],
)
async def get_audit(
    log_id: UUID,
    session: AsyncSession = Depends(get_tenant_session),
):
    row = await session.get(AuditLog, log_id)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    return row
