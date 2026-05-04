"""Billing plans and usage tracking."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import session_scope
from app.models.billing import UsageEvent

logger = structlog.get_logger()


@dataclass(frozen=True)
class Plan:
    code: str
    name: str
    price_usd_per_month: int
    monthly_agent_runs: int  # 0 = unlimited
    monthly_build_minutes: int
    seats: int
    features: tuple[str, ...]


PLANS: dict[str, Plan] = {
    "free": Plan(
        code="free",
        name="Free",
        price_usd_per_month=0,
        monthly_agent_runs=200,
        monthly_build_minutes=300,
        seats=3,
        features=("Code review", "Build & test", "1 environment"),
    ),
    "team": Plan(
        code="team",
        name="Team",
        price_usd_per_month=99,
        monthly_agent_runs=5_000,
        monthly_build_minutes=5_000,
        seats=15,
        features=(
            "Everything in Free",
            "Deploy agent",
            "MonitorAgent + IncidentAgent",
            "SSO (OIDC)",
        ),
    ),
    "enterprise": Plan(
        code="enterprise",
        name="Enterprise",
        price_usd_per_month=499,
        monthly_agent_runs=0,  # unlimited
        monthly_build_minutes=0,
        seats=200,
        features=(
            "Everything in Team",
            "Audit log export",
            "Backup / DR",
            "Priority support",
            "SAML SSO",
        ),
    ),
}


def get_plan(code: str | None) -> Plan:
    return PLANS.get((code or "free").lower(), PLANS["free"])


async def record_usage(
    *,
    tenant_schema: str,
    kind: str,
    quantity: int = 1,
    actor_id: UUID | None = None,
    payload: dict[str, Any] | None = None,
) -> None:
    """Append a usage event. Best-effort: logs and swallows on failure."""
    try:
        async with session_scope(tenant_schema=tenant_schema) as session:
            session.add(
                UsageEvent(
                    kind=kind,
                    quantity=quantity,
                    actor_id=actor_id,
                    occurred_at=datetime.now(UTC),
                    payload=payload or {},
                )
            )
    except Exception as exc:  # pragma: no cover
        logger.warning("usage_record_failed", kind=kind, error=str(exc))


async def usage_summary(
    *, session: AsyncSession, since: datetime
) -> dict[str, int]:
    """Aggregate usage by kind since ``since``."""
    rows = await session.execute(
        select(UsageEvent.kind, func.coalesce(func.sum(UsageEvent.quantity), 0))
        .where(UsageEvent.occurred_at >= since)
        .group_by(UsageEvent.kind)
    )
    return {kind: int(qty) for kind, qty in rows.all()}
