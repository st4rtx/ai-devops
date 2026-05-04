"""Backup / DR endpoints (owner-only)."""
from __future__ import annotations

from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import (
    get_current_tenant_id,
    get_current_user_id,
    get_platform_session,
)
from app.core.rbac import require_role
from app.models.platform import Tenant
from app.services.audit import record as audit_record
from app.services.backup import create_backup

logger = structlog.get_logger()
router = APIRouter()


class BackupOut(BaseModel):
    started_at: str
    finished_at: str
    size_bytes: int
    location: str | None
    schema: str
    tenant_bucket: str | None


@router.post(
    "/backups/run",
    response_model=BackupOut,
    dependencies=[require_role("owner")],
)
async def run_backup(
    tenant_id: UUID = Depends(get_current_tenant_id),
    actor_id: UUID = Depends(get_current_user_id),
    plat: AsyncSession = Depends(get_platform_session),
):
    tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")

    meta = await create_backup(
        slug=tenant.slug, schema=tenant.schema_name, bucket=tenant.bucket
    )

    await audit_record(
        tenant_schema=tenant.schema_name,
        actor_id=actor_id,
        action="backup.run",
        resource_type="tenant",
        resource_id=str(tenant_id),
        payload={
            "size_bytes": meta["size_bytes"],
            "location": meta["location"],
        },
    )
    return BackupOut(**meta)
