"""Billing: plans, current plan, usage summary."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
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
    get_tenant_session,
)
from app.core.rbac import require_role
from app.models.platform import Tenant
from app.services.audit import record as audit_record
from app.services.billing import PLANS, get_plan, usage_summary

logger = structlog.get_logger()
router = APIRouter()


class PlanOut(BaseModel):
    code: str
    name: str
    price_usd_per_month: int
    monthly_agent_runs: int
    monthly_build_minutes: int
    seats: int
    features: list[str]


class CurrentPlanOut(BaseModel):
    plan: PlanOut
    usage: dict[str, int]
    period_start: datetime
    period_end: datetime
    over_limit: dict[str, bool]


class ChangePlanRequest(BaseModel):
    code: str


def _plan_to_out(p) -> PlanOut:
    return PlanOut(
        code=p.code,
        name=p.name,
        price_usd_per_month=p.price_usd_per_month,
        monthly_agent_runs=p.monthly_agent_runs,
        monthly_build_minutes=p.monthly_build_minutes,
        seats=p.seats,
        features=list(p.features),
    )


@router.get("/billing/plans", response_model=list[PlanOut])
async def list_plans():
    return [_plan_to_out(p) for p in PLANS.values()]


@router.get("/billing/current", response_model=CurrentPlanOut)
async def current_plan(
    tenant_id: UUID = Depends(get_current_tenant_id),
    plat: AsyncSession = Depends(get_platform_session),
    session: AsyncSession = Depends(get_tenant_session),
):
    tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
    plan = get_plan(tenant.plan)

    now = datetime.now(UTC)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = (start + timedelta(days=32)).replace(day=1)

    usage: dict[str, int] = {}
    try:
        usage = await usage_summary(session=session, since=start)
    except Exception:
        # Table may not exist yet for older tenants — degrade gracefully.
        usage = {}

    over = {
        "agent_runs": (
            plan.monthly_agent_runs > 0
            and usage.get("agent_run", 0) > plan.monthly_agent_runs
        ),
        "build_minutes": (
            plan.monthly_build_minutes > 0
            and usage.get("build_minute", 0) > plan.monthly_build_minutes
        ),
    }

    return CurrentPlanOut(
        plan=_plan_to_out(plan),
        usage=usage,
        period_start=start,
        period_end=end,
        over_limit=over,
    )


@router.post(
    "/billing/change-plan",
    response_model=PlanOut,
    dependencies=[require_role("owner")],
)
async def change_plan(
    payload: ChangePlanRequest,
    tenant_id: UUID = Depends(get_current_tenant_id),
    actor_id: UUID = Depends(get_current_user_id),
    plat: AsyncSession = Depends(get_platform_session),
):
    code = payload.code.lower()
    if code not in PLANS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown plan code")
    tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")

    old = tenant.plan
    tenant.plan = code
    await plat.flush()

    await audit_record(
        tenant_schema=tenant.schema_name,
        actor_id=actor_id,
        action="billing.change_plan",
        resource_type="tenant",
        resource_id=str(tenant_id),
        payload={"from": old, "to": code},
    )
    return _plan_to_out(get_plan(code))
