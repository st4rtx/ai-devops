"""Incidents + alerts endpoints."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import (
    get_current_tenant_id,
    get_current_user_id,
    get_tenant_session,
)
from app.core.rbac import require_role
from app.db.session import session_scope
from app.models.incident import Alert, Incident
from app.models.platform import Tenant
from app.models.tenant import AgentRun

logger = structlog.get_logger()
router = APIRouter()


class AlertOut(BaseModel):
    id: UUID
    fingerprint: str
    name: str
    severity: str
    status: str
    summary: str | None
    description: str | None
    labels: dict
    starts_at: datetime | None
    resolved_at: datetime | None
    incident_id: UUID | None
    created_at: datetime

    class Config:
        from_attributes = True


class IncidentOut(BaseModel):
    id: UUID
    title: str
    severity: str
    status: str
    summary: str | None
    runbook_id: UUID | None
    runbook_status: str | None
    timeline: list
    github_issue_url: str | None
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


class IncidentDetailOut(IncidentOut):
    runbook_logs: str | None


class AlertIngest(BaseModel):
    """Alertmanager-shaped payload (just the fields we use)."""

    alerts: list[dict]


# -------- Alerts --------


@router.get("/alerts", response_model=list[AlertOut])
async def list_alerts(
    session: AsyncSession = Depends(get_tenant_session),
):
    rows = await session.scalars(select(Alert).order_by(Alert.created_at.desc()).limit(200))
    return list(rows)


@router.post("/alerts/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest_alerts(
    payload: AlertIngest,
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Push one or more alerts through the MonitorAgent.

    Configure Alertmanager's webhook receiver to call this with the tenant's
    JWT — the tenant is resolved from the token like every other API call.
    """
    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
        if not tenant:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
        tenant_slug = tenant.slug
        schema = tenant.schema_name

    queued: list[str] = []
    for alert in payload.alerts:
        async with session_scope(tenant_schema=schema) as session:
            run = AgentRun(
                agent_type="monitor",
                status="pending",
                input_payload={
                    "tenant_slug": tenant_slug,
                    "alert": alert,
                },
            )
            session.add(run)
            await session.flush()
            run_id = str(run.id)

        from app.workers.tasks import run_agent_task

        run_agent_task.delay(str(tenant_id), run_id)
        queued.append(run_id)
    return {"queued": queued, "count": len(queued)}


# -------- Incidents --------


@router.get("/incidents", response_model=list[IncidentOut])
async def list_incidents(
    session: AsyncSession = Depends(get_tenant_session),
):
    rows = await session.scalars(
        select(Incident).order_by(Incident.created_at.desc()).limit(200)
    )
    return list(rows)


@router.get("/incidents/{incident_id}", response_model=IncidentDetailOut)
async def get_incident(
    incident_id: UUID,
    session: AsyncSession = Depends(get_tenant_session),
):
    inc = await session.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found")
    return inc


@router.post(
    "/incidents/{incident_id}/ack",
    response_model=IncidentOut,
    dependencies=[require_role("member")],
)
async def acknowledge_incident(
    incident_id: UUID,
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    inc = await session.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found")
    if inc.status == "resolved":
        return inc
    inc.status = "acknowledged"
    inc.acknowledged_by = actor_id
    inc.acknowledged_at = datetime.now(UTC)
    tl = list(inc.timeline or [])
    tl.append(
        {
            "at": datetime.now(UTC).isoformat(),
            "kind": "ack",
            "message": "Acknowledged by operator",
        }
    )
    inc.timeline = tl
    await session.flush()
    return inc


@router.post(
    "/incidents/{incident_id}/resolve",
    response_model=IncidentOut,
    dependencies=[require_role("member")],
)
async def resolve_incident(
    incident_id: UUID,
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    inc = await session.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found")
    inc.status = "resolved"
    inc.resolved_by = actor_id
    inc.resolved_at = datetime.now(UTC)
    tl = list(inc.timeline or [])
    tl.append(
        {
            "at": datetime.now(UTC).isoformat(),
            "kind": "resolve",
            "message": "Resolved by operator",
        }
    )
    inc.timeline = tl
    await session.flush()
    return inc


@router.post(
    "/incidents/{incident_id}/run-runbook",
    response_model=IncidentOut,
    dependencies=[require_role("admin")],
)
async def run_runbook(
    incident_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    inc = await session.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found")
    if not inc.runbook_id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Incident has no runbook attached",
        )

    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
        tenant_slug = tenant.slug if tenant else ""

    inc.runbook_status = "running"
    tl = list(inc.timeline or [])
    tl.append(
        {
            "at": datetime.now(UTC).isoformat(),
            "kind": "runbook",
            "message": "Runbook started",
        }
    )
    inc.timeline = tl
    await session.flush()

    run = AgentRun(
        agent_type="incident",
        status="pending",
        triggered_by=actor_id,
        input_payload={
            "tenant_slug": tenant_slug,
            "incident_id": str(incident_id),
        },
    )
    session.add(run)
    await session.flush()

    from app.workers.tasks import run_agent_task

    run_agent_task.delay(str(tenant_id), str(run.id))
    return inc
