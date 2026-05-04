"""Celery tasks for executing agents asynchronously."""
import asyncio
from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy import select

from app.agents.registry import get_agent
from app.db.session import session_scope
from app.models.build import BuildRun, Deployment
from app.models.integration import PullRequestReview
from app.models.platform import Tenant
from app.models.tenant import AgentRun, Repository
from app.realtime.event_bus import bus
from app.workers.celery_app import celery_app

logger = structlog.get_logger()


@celery_app.task(name="agents.run_agent")
def run_agent_task(tenant_id: str, run_id: str) -> dict:
    return asyncio.run(_run(tenant_id, run_id))


async def _resolve_schema(tenant_id: str) -> str:
    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == UUID(tenant_id)))
        if not tenant:
            raise RuntimeError(f"Tenant {tenant_id} not found")
        return tenant.schema_name


async def _run(tenant_id: str, run_id: str) -> dict:
    schema = await _resolve_schema(tenant_id)

    async with session_scope(tenant_schema=schema) as session:
        run = await session.get(AgentRun, UUID(run_id))
        if not run:
            raise RuntimeError(f"Run {run_id} not found")
        run.status = "running"
        run.started_at = datetime.now(UTC)
        await session.flush()

    await bus.publish(tenant_id, {"type": "agent.run.started", "run_id": run_id})

    output: dict = {}
    error: str | None = None
    status = "succeeded"
    try:
        agent = get_agent(run.agent_type)
        state = {"tenant_id": tenant_id, "run_id": run_id, "input": run.input_payload}
        result = await agent.run(state)
        output = result.get("result", {}) or {}
    except Exception as exc:  # noqa: BLE001
        logger.exception("agent_failed", error=str(exc))
        status = "failed"
        error = str(exc)

    async with session_scope(tenant_schema=schema) as session:
        run = await session.get(AgentRun, UUID(run_id))
        if run is None:
            return {"run_id": run_id, "status": "missing"}
        run.status = status
        run.error = error
        run.output_payload = output
        run.finished_at = datetime.now(UTC)
        await session.flush()

        # Persist BuildRun results.
        if run.agent_type == "build_test":
            inp = run.input_payload or {}
            build_id = inp.get("build_run_id")
            if build_id:
                build = await session.get(BuildRun, UUID(build_id))
                if build:
                    build.status = "succeeded" if status == "succeeded" and (
                        output.get("build_exit_code") == 0
                        and output.get("test_exit_code") == 0
                    ) else "failed"
                    build.language = output.get("language")
                    build.summary = output.get("summary")
                    build.build_exit_code = output.get("build_exit_code")
                    build.test_exit_code = output.get("test_exit_code")
                    build.tests_passed = int(output.get("tests_passed") or 0)
                    build.tests_failed = int(output.get("tests_failed") or 0)
                    build.build_logs = output.get("build_logs")
                    build.test_logs = output.get("test_logs")
                    build.started_at = run.started_at
                    build.finished_at = run.finished_at
                    await session.flush()

        # Auto-chain monitor -> incident when runbook.auto_run is true.
        if run.agent_type == "monitor" and status == "succeeded":
            inp = run.input_payload or {}
            tenant_slug = inp.get("tenant_slug")
            inc_id = output.get("incident_id")
            rb_id = output.get("runbook_id")
            if output.get("auto_run") and inc_id and rb_id and tenant_slug:
                follow = AgentRun(
                    agent_type="incident",
                    status="pending",
                    input_payload={
                        "tenant_slug": tenant_slug,
                        "incident_id": inc_id,
                    },
                )
                session.add(follow)
                await session.flush()
                from app.workers.tasks import run_agent_task as _self

                _self.delay(tenant_id, str(follow.id))

        # Persist Deployment results.
        if run.agent_type == "deploy":
            inp = run.input_payload or {}
            dep_id = inp.get("deployment_id")
            if dep_id:
                dep = await session.get(Deployment, UUID(dep_id))
                if dep:
                    dep.status = status if status == "succeeded" else "failed"
                    dep.logs = (output.get("logs") or "")[:50000]
                    dep.notes = output.get("summary")
                    dep.started_at = run.started_at
                    dep.finished_at = run.finished_at
                    await session.flush()

        # Special handling for code_review: persist PullRequestReview row.
        if run.agent_type == "code_review" and status == "succeeded":
            inp = run.input_payload or {}
            repo: Repository | None = await session.get(
                Repository, UUID(inp["repository_id"])
            ) if inp.get("repository_id") else None
            if repo:
                review = PullRequestReview(
                    repository_id=repo.id,
                    pr_number=inp["pr_number"],
                    pr_title=inp.get("pr_title", ""),
                    pr_url=inp.get("pr_url", ""),
                    head_sha=inp.get("head_sha", ""),
                    status="completed",
                    summary=output.get("summary"),
                    findings=output.get("findings", []),
                    score=output.get("score"),
                    agent_run_id=run.id,
                    posted_comment_url=output.get("comment_url"),
                )
                session.add(review)
                await session.flush()

    await bus.publish(
        tenant_id,
        {
            "type": "agent.run.finished",
            "run_id": run_id,
            "status": status,
            "agent_type": run.agent_type,
            "summary": output.get("summary"),
            "score": output.get("score"),
        },
    )
    return {"run_id": run_id, "status": status}
