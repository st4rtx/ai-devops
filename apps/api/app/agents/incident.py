"""IncidentAgent — runs a runbook for an open incident.

State input expected:
    tenant_id: str
    tenant_slug: str
    incident_id: str
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import structlog
from langgraph.graph import END, StateGraph
from sqlalchemy import select

from app.agents.base import AgentState, StageAgent
from app.db.session import session_scope
from app.models.incident import Incident, Runbook
from app.models.platform import Tenant
from app.services.k8s_runner import JobSpec, run_job

logger = structlog.get_logger()


async def _schema_for(tenant_id: str) -> str:
    async with session_scope(tenant_schema=None) as plat:
        import uuid

        tenant = await plat.scalar(select(Tenant).where(Tenant.id == uuid.UUID(tenant_id)))
        if not tenant:
            raise RuntimeError("tenant not found")
        return tenant.schema_name


async def load_runbook(state: AgentState) -> dict[str, Any]:
    tenant_id = state["tenant_id"]
    incident_id = state["input"]["incident_id"]
    schema = await _schema_for(tenant_id)

    import uuid

    async with session_scope(tenant_schema=schema) as session:
        inc = await session.get(Incident, uuid.UUID(incident_id))
        if not inc:
            raise RuntimeError("incident not found")
        if not inc.runbook_id:
            return {
                "result": {
                    "incident_id": incident_id,
                    "skipped": True,
                    "reason": "no runbook attached",
                }
            }
        rb = await session.get(Runbook, inc.runbook_id)
        if not rb:
            return {
                "result": {
                    "incident_id": incident_id,
                    "skipped": True,
                    "reason": "runbook missing",
                }
            }
        return {
            "actions_taken": [{"step": "load_runbook", "name": rb.name}],
            "result": {
                "incident_id": incident_id,
                "runbook_name": rb.name,
                "steps": list(rb.steps or []),
            },
        }


async def execute_steps(state: AgentState) -> dict[str, Any]:
    r = state["result"]
    if r.get("skipped"):
        return {
            "actions_taken": (state.get("actions_taken") or [])
            + [{"step": "execute", "skipped": True}],
            "result": {**r, "logs": "[skipped — no runbook]", "exit_code": 0},
        }

    inp = state["input"]
    tenant_slug = inp["tenant_slug"]
    steps = r.get("steps") or []
    if not steps:
        return {
            "actions_taken": (state.get("actions_taken") or [])
            + [{"step": "execute", "empty": True}],
            "result": {**r, "logs": "[runbook has no steps]", "exit_code": 0},
        }

    image = "alpine:3.19"
    parts: list[str] = []
    for s in steps:
        cmd = s.get("command", "")
        nm = s.get("name", "step")
        parts.append(f"echo '--- {nm} ---'; {cmd}")
    script = " && ".join(parts) + " && echo '---RUNBOOK_OK---'"

    spec = JobSpec(
        image=image,
        command=["sh", "-c", script],
        timeout_seconds=900,
    )
    handle, result = await run_job(tenant_slug, spec)

    return {
        "actions_taken": (state.get("actions_taken") or [])
        + [
            {
                "step": "execute",
                "exit_code": result.exit_code,
                "backend": handle.backend,
                "duration_s": round(result.duration_seconds, 1),
            }
        ],
        "result": {
            **r,
            "logs": result.logs,
            "exit_code": result.exit_code,
        },
    }


async def finalize(state: AgentState) -> dict[str, Any]:
    tenant_id = state["tenant_id"]
    r = state["result"]
    incident_id = r["incident_id"]
    ok = r.get("exit_code") == 0 and (
        r.get("skipped") or "RUNBOOK_OK" in (r.get("logs") or "")
    )
    runbook_status = "skipped" if r.get("skipped") else ("succeeded" if ok else "failed")
    schema = await _schema_for(tenant_id)

    import uuid

    async with session_scope(tenant_schema=schema) as session:
        inc = await session.get(Incident, uuid.UUID(incident_id))
        if inc:
            inc.runbook_status = runbook_status
            inc.runbook_logs = (r.get("logs") or "")[:50000]
            tl = list(inc.timeline or [])
            tl.append(
                {
                    "at": datetime.now(UTC).isoformat(),
                    "kind": "runbook",
                    "message": f"Runbook {runbook_status}",
                }
            )
            inc.timeline = tl
            if runbook_status == "succeeded":
                inc.status = "resolved"
                inc.resolved_at = datetime.now(UTC)
            await session.flush()

    return {
        "actions_taken": (state.get("actions_taken") or [])
        + [{"step": "finalize", "runbook_status": runbook_status}],
        "result": {
            **r,
            "runbook_status": runbook_status,
            "summary": f"Runbook {r.get('runbook_name', '')} {runbook_status}",
        },
    }


class IncidentAgent(StageAgent):
    name = "incident"
    description = "Runs a runbook for an incident and updates its timeline."

    def build_graph(self):
        g = StateGraph(AgentState)
        g.add_node("load", load_runbook)
        g.add_node("execute", execute_steps)
        g.add_node("finalize", finalize)
        g.set_entry_point("load")
        g.add_edge("load", "execute")
        g.add_edge("execute", "finalize")
        g.add_edge("finalize", END)
        return g.compile()
