"""MonitorAgent — ingests an alert payload, decides routing.

State input expected:
    tenant_id: str
    tenant_slug: str
    alert: dict   (Alertmanager-style payload — single alert)
"""
from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

import structlog
from langgraph.graph import END, StateGraph
from sqlalchemy import select

from app.agents.base import AgentState, StageAgent
from app.db.session import session_scope
from app.models.incident import Alert, Incident, Runbook
from app.models.platform import Tenant
from app.observability.notifier import send_slack

logger = structlog.get_logger()


def _resolve_schema_sync(_tenant_id: str) -> None:
    raise NotImplementedError


async def _schema_for(tenant_id: str) -> str:
    async with session_scope(tenant_schema=None) as plat:
        import uuid

        tenant = await plat.scalar(select(Tenant).where(Tenant.id == uuid.UUID(tenant_id)))
        if not tenant:
            raise RuntimeError("tenant not found")
        return tenant.schema_name


def _matches(rb: Runbook, alert_labels: dict) -> bool:
    if not rb.match:
        return False
    for key, pattern in rb.match.items():
        v = alert_labels.get(key)
        if v is None:
            return False
        try:
            if not re.search(str(pattern), str(v)):
                return False
        except re.error:
            if str(pattern) != str(v):
                return False
    return True


async def ingest_alert(state: AgentState) -> dict[str, Any]:
    """Persist the alert (idempotent on fingerprint), correlate to incident."""
    tenant_id = state["tenant_id"]
    inp = state["input"]
    alert = inp["alert"]
    labels = alert.get("labels", {}) or {}
    annotations = alert.get("annotations", {}) or {}
    name = labels.get("alertname") or "UnnamedAlert"
    severity = labels.get("severity") or alert.get("severity") or "warning"
    fingerprint = (
        alert.get("fingerprint")
        or f"{name}:{labels.get('namespace', '')}:{labels.get('service', '')}:{labels.get('instance', '')}"
    )
    starts_at_str = alert.get("startsAt") or alert.get("starts_at")
    starts_at = None
    try:
        if starts_at_str:
            starts_at = datetime.fromisoformat(starts_at_str.replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        starts_at = None

    schema = await _schema_for(tenant_id)
    async with session_scope(tenant_schema=schema) as session:
        existing = await session.scalar(
            select(Alert).where(Alert.fingerprint == fingerprint)
        )
        if existing:
            existing.status = alert.get("status") or "firing"
            existing.severity = severity
            existing.summary = annotations.get("summary") or existing.summary
            existing.description = annotations.get("description") or existing.description
            existing.labels = labels
            existing.annotations = annotations
            await session.flush()
            alert_id = str(existing.id)
            incident_id = str(existing.incident_id) if existing.incident_id else None
        else:
            row = Alert(
                fingerprint=fingerprint,
                name=name,
                severity=severity,
                status=alert.get("status") or "firing",
                summary=annotations.get("summary"),
                description=annotations.get("description"),
                labels=labels,
                annotations=annotations,
                starts_at=starts_at or datetime.now(UTC),
            )
            session.add(row)
            await session.flush()
            alert_id = str(row.id)
            incident_id = None

    return {
        "actions_taken": [
            {"step": "ingest", "fingerprint": fingerprint, "alert_id": alert_id}
        ],
        "result": {
            "alert_id": alert_id,
            "incident_id": incident_id,
            "name": name,
            "severity": severity,
            "labels": labels,
            "summary": annotations.get("summary"),
        },
    }


async def correlate_and_route(state: AgentState) -> dict[str, Any]:
    """Open or attach an Incident; pick a Runbook; notify Slack."""
    tenant_id = state["tenant_id"]
    r = state["result"]
    schema = await _schema_for(tenant_id)
    matched_runbook_id: str | None = None
    incident_id = r.get("incident_id")
    auto_run = False

    async with session_scope(tenant_schema=schema) as session:
        # Find a matching runbook.
        runbooks = list(await session.scalars(select(Runbook)))
        chosen: Runbook | None = None
        for rb in runbooks:
            if _matches(rb, r["labels"]):
                chosen = rb
                break
        if chosen:
            matched_runbook_id = str(chosen.id)
            auto_run = bool(chosen.auto_run)

        if not incident_id:
            incident = Incident(
                title=r["name"],
                severity=r["severity"],
                status="open",
                summary=r.get("summary"),
                runbook_id=chosen.id if chosen else None,
                timeline=[
                    {
                        "at": datetime.now(UTC).isoformat(),
                        "kind": "alert",
                        "message": f"Alert {r['name']} fired",
                    }
                ],
            )
            session.add(incident)
            await session.flush()
            incident_id = str(incident.id)

            # Link alert -> incident.
            import uuid

            alert_row = await session.get(Alert, uuid.UUID(r["alert_id"]))
            if alert_row:
                alert_row.incident_id = incident.id
                await session.flush()
        else:
            import uuid

            inc = await session.get(Incident, uuid.UUID(incident_id))
            if inc:
                tl = list(inc.timeline or [])
                tl.append(
                    {
                        "at": datetime.now(UTC).isoformat(),
                        "kind": "alert",
                        "message": f"Alert {r['name']} re-fired",
                    }
                )
                inc.timeline = tl
                if chosen and not inc.runbook_id:
                    inc.runbook_id = chosen.id
                await session.flush()

    text = (
        f":rotating_light: *{r['name']}* ({r['severity']}) — "
        f"{r.get('summary') or 'no summary'} — incident `{incident_id}`"
    )
    sent = await send_slack(text)

    return {
        "actions_taken": (state.get("actions_taken") or [])
        + [
            {
                "step": "route",
                "incident_id": incident_id,
                "runbook_id": matched_runbook_id,
                "slack_sent": sent,
                "auto_run": auto_run,
            }
        ],
        "result": {
            **r,
            "incident_id": incident_id,
            "runbook_id": matched_runbook_id,
            "auto_run": auto_run,
            "summary": (
                f"Alert {r['name']} routed to incident "
                f"(runbook={'yes' if matched_runbook_id else 'no'}, slack={'sent' if sent else 'skipped'})"
            ),
        },
    }


class MonitorAgent(StageAgent):
    name = "monitor"
    description = "Ingests an alert, opens/updates an incident, picks a runbook, notifies."

    def build_graph(self):
        g = StateGraph(AgentState)
        g.add_node("ingest", ingest_alert)
        g.add_node("route", correlate_and_route)
        g.set_entry_point("ingest")
        g.add_edge("ingest", "route")
        g.add_edge("route", END)
        return g.compile()
