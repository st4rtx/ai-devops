"""Celery tasks for executing agents asynchronously."""
import asyncio
from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy import select

from app.agents.registry import get_agent
from app.db.session import session_scope
from app.models.platform import Tenant
from app.models.tenant import AgentRun
from app.workers.celery_app import celery_app

logger = structlog.get_logger()


@celery_app.task(name="agents.run_agent")
def run_agent_task(tenant_id: str, run_id: str) -> dict:
    return asyncio.run(_run(tenant_id, run_id))


async def _run(tenant_id: str, run_id: str) -> dict:
    # Resolve schema from platform
    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == UUID(tenant_id)))
        if not tenant:
            raise RuntimeError(f"Tenant {tenant_id} not found")
        schema = tenant.schema_name

    async with session_scope(tenant_schema=schema) as session:
        run = await session.get(AgentRun, UUID(run_id))
        if not run:
            raise RuntimeError(f"Run {run_id} not found")
        run.status = "running"
        run.started_at = datetime.now(UTC)
        await session.flush()

        try:
            agent = get_agent(run.agent_type)
            state = {"tenant_id": tenant_id, "run_id": run_id, "input": run.input_payload}
            result = await agent.run(state)
            run.output_payload = result.get("result", {})
            run.status = "succeeded"
        except Exception as exc:  # noqa: BLE001
            logger.exception("agent_failed", error=str(exc))
            run.status = "failed"
            run.error = str(exc)
        finally:
            run.finished_at = datetime.now(UTC)
            await session.flush()

        return {"run_id": run_id, "status": run.status}
