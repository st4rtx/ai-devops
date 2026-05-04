"""Monitoring endpoints — metrics, logs, runbooks."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import (
    get_current_tenant_id,
    get_tenant_session,
)
from app.core.rbac import require_role
from app.db.session import session_scope
from app.models.incident import Runbook
from app.models.platform import Tenant
from app.observability import loki, prometheus
from app.provisioning.k8s import namespace_for

logger = structlog.get_logger()
router = APIRouter()


class SeriesOut(BaseModel):
    name: str
    labels: dict[str, str]
    samples: list[list[float]]  # [[timestamp, value], ...]


class LogEntryOut(BaseModel):
    timestamp: float
    level: str
    message: str
    labels: dict[str, str]


class RunbookIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str | None = None
    match: dict = Field(default_factory=dict)
    steps: list[dict[str, Any]] = Field(default_factory=list)
    auto_run: bool = False


class RunbookOut(BaseModel):
    id: UUID
    name: str
    description: str | None
    match: dict
    steps: list[Any]
    auto_run: bool
    created_at: datetime

    class Config:
        from_attributes = True


async def _tenant_namespace(tenant_id: UUID) -> str:
    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
        if not tenant:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
        return tenant.namespace or namespace_for(tenant.slug)


# ---------- Metrics ----------


@router.get("/metrics", response_model=list[SeriesOut])
async def metrics(
    query: str = Query("rate(http_requests_total[5m])"),
    minutes: int = Query(60, ge=5, le=1440),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    namespace = await _tenant_namespace(tenant_id)
    series = await prometheus.query_range(query, namespace=namespace, minutes=minutes)
    return [
        SeriesOut(
            name=s.name,
            labels=s.labels,
            samples=[[sm.timestamp, sm.value] for sm in s.samples],
        )
        for s in series
    ]


@router.get("/metrics/live-alerts", response_model=list[dict])
async def live_alerts(
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    namespace = await _tenant_namespace(tenant_id)
    return await prometheus.alerts(namespace=namespace)


# ---------- Logs ----------


@router.get("/logs", response_model=list[LogEntryOut])
async def logs(
    query: str = Query(""),
    minutes: int = Query(30, ge=1, le=1440),
    limit: int = Query(200, ge=1, le=1000),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    namespace = await _tenant_namespace(tenant_id)
    entries = await loki.search_logs(
        query, namespace=namespace, minutes=minutes, limit=limit
    )
    return [
        LogEntryOut(
            timestamp=e.timestamp,
            level=e.level,
            message=e.message,
            labels=e.labels,
        )
        for e in entries
    ]


# ---------- Runbooks ----------


@router.get("/runbooks", response_model=list[RunbookOut])
async def list_runbooks(
    session: AsyncSession = Depends(get_tenant_session),
):
    rows = await session.scalars(select(Runbook).order_by(Runbook.created_at.desc()))
    return list(rows)


@router.post(
    "/runbooks",
    response_model=RunbookOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_role("admin")],
)
async def create_runbook(
    payload: RunbookIn,
    session: AsyncSession = Depends(get_tenant_session),
):
    existing = await session.scalar(select(Runbook).where(Runbook.name == payload.name))
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "Runbook with this name exists")
    rb = Runbook(
        name=payload.name,
        description=payload.description,
        match=payload.match,
        steps=payload.steps,
        auto_run=payload.auto_run,
    )
    session.add(rb)
    await session.flush()
    return rb


@router.delete(
    "/runbooks/{runbook_id}",
    dependencies=[require_role("admin")],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_runbook(
    runbook_id: UUID,
    session: AsyncSession = Depends(get_tenant_session),
):
    rb = await session.get(Runbook, runbook_id)
    if not rb:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Runbook not found")
    await session.delete(rb)
