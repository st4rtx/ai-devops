"""Build & test runs."""
from __future__ import annotations

from datetime import datetime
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
from app.models.build import BuildRun
from app.models.platform import Tenant
from app.models.tenant import AgentRun, Repository

logger = structlog.get_logger()
router = APIRouter()


class BuildRunOut(BaseModel):
    id: UUID
    repository_id: UUID
    git_ref: str
    pr_number: int | None
    status: str
    language: str | None
    summary: str | None
    build_exit_code: int | None
    test_exit_code: int | None
    tests_passed: int
    tests_failed: int
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


class BuildLogsOut(BaseModel):
    id: UUID
    status: str
    build_logs: str | None
    test_logs: str | None


class TriggerBuild(BaseModel):
    repository_id: UUID
    git_ref: str = "main"
    pr_number: int | None = None


@router.get("", response_model=list[BuildRunOut])
async def list_builds(
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    rows = await session.scalars(
        select(BuildRun).order_by(BuildRun.created_at.desc()).limit(100)
    )
    return list(rows)


@router.get("/{build_id}", response_model=BuildLogsOut)
async def get_build(
    build_id: UUID,
    session: AsyncSession = Depends(get_tenant_session),
):
    run = await session.get(BuildRun, build_id)
    if not run:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "BuildRun not found")
    return BuildLogsOut(
        id=run.id,
        status=run.status,
        build_logs=run.build_logs,
        test_logs=run.test_logs,
    )


@router.post(
    "",
    response_model=BuildRunOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_role("member")],
)
async def trigger_build(
    payload: TriggerBuild,
    tenant_id: UUID = Depends(get_current_tenant_id),
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    repo = await session.get(Repository, payload.repository_id)
    if not repo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Repository not found")

    # Look up tenant slug for the K8s namespace mapping.
    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
        if not tenant:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
        tenant_slug = tenant.slug

    # Find the GitHub integration in the tenant schema.
    from app.models.integration import Integration

    integ = await session.scalar(
        select(Integration).where(Integration.provider == "github").limit(1)
    )
    if not integ:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Connect a GitHub integration before triggering builds",
        )

    build = BuildRun(
        repository_id=repo.id,
        git_ref=payload.git_ref,
        pr_number=payload.pr_number,
        triggered_by=actor_id,
        status="pending",
    )
    session.add(build)
    await session.flush()

    agent = AgentRun(
        agent_type="build_test",
        status="pending",
        triggered_by=actor_id,
        input_payload={
            "tenant_slug": tenant_slug,
            "repository_id": str(repo.id),
            "repo_full_name": repo.full_name,
            "git_ref": payload.git_ref,
            "integration_id": str(integ.id),
            "build_run_id": str(build.id),
        },
    )
    session.add(agent)
    await session.flush()
    build.agent_run_id = agent.id
    await session.flush()

    from app.workers.tasks import run_agent_task

    run_agent_task.delay(str(tenant_id), str(agent.id))
    return build
