"""Audit log service — writes immutable records into per-tenant audit_logs."""
from __future__ import annotations

from typing import Any
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import session_scope
from app.models.tenant import AuditLog

logger = structlog.get_logger()


async def record(
    *,
    tenant_schema: str | None,
    actor_id: UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    payload: dict[str, Any] | None = None,
    session: AsyncSession | None = None,
) -> None:
    """Persist a single audit event.

    If ``session`` is given, append to it (caller commits). Otherwise open a
    short-lived session scoped to ``tenant_schema``. Failures are logged but
    swallowed — auditing must never break the user's request.
    """
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        payload=payload or {},
    )
    try:
        if session is not None:
            session.add(entry)
            return
        async with session_scope(tenant_schema=tenant_schema) as s:
            s.add(entry)
    except Exception as exc:  # pragma: no cover - logged not raised
        logger.warning(
            "audit_log_failed",
            action=action,
            resource_type=resource_type,
            error=str(exc),
        )


def derive_action(method: str, path: str) -> str:
    """Map HTTP verb + path to a stable audit action key."""
    method = method.upper()
    # Trim /api/v1 prefix and trailing slashes.
    p = path
    if p.startswith("/api/v1"):
        p = p[len("/api/v1") :]
    p = p.strip("/").split("?", 1)[0]
    head = p.split("/")[0] or "root"
    return f"{method.lower()}.{head}"
