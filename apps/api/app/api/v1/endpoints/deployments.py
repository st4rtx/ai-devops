"""Environments + deployments."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import (
    get_current_tenant_id,
    get_current_user_id,
    get_tenant_session,
)
from app.core.rbac import require_role
from app.db.session import session_scope
from app.models.build import BuildRun, Deployment, Environment
from app.models.platform import Tenant
from app.models.tenant import AgentRun, Repository
from app.provisioning.k8s import namespace_for

logger = structlog.get_logger()
router = APIRouter()


# -------- Environments --------


class EnvironmentIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    kind: str = "dev"
    requires_approval: bool = False
    config: dict = Field(default_factory=dict)
    server_profile_id: UUID | None = None


class EnvironmentOut(BaseModel):
    id: UUID
    name: str
    kind: str
    namespace: str
    requires_approval: bool
    config: dict
    server_profile_id: UUID | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class EnvironmentPatch(BaseModel):
    requires_approval: bool | None = None
    config: dict | None = None
    server_profile_id: UUID | None = None


@router.get("/environments", response_model=list[EnvironmentOut])
async def list_environments(
    session: AsyncSession = Depends(get_tenant_session),
):
    rows = await session.scalars(
        select(Environment).order_by(Environment.created_at.asc())
    )
    return list(rows)


@router.post(
    "/environments",
    response_model=EnvironmentOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_role("admin")],
)
async def create_environment(
    payload: EnvironmentIn,
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
        if not tenant:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
        slug = tenant.slug

    base_ns = namespace_for(slug)
    ns = base_ns if payload.kind == "dev" else f"{base_ns}-{payload.kind}"

    existing = await session.scalar(
        select(Environment).where(Environment.name == payload.name)
    )
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "Environment exists")

    env = Environment(
        name=payload.name,
        kind=payload.kind,
        namespace=ns,
        requires_approval=payload.requires_approval or payload.kind == "prod",
        config=payload.config,
        server_profile_id=payload.server_profile_id,
    )
    session.add(env)
    await session.flush()
    return env


@router.patch(
    "/environments/{environment_id}",
    response_model=EnvironmentOut,
    dependencies=[require_role("admin")],
)
async def update_environment(
    environment_id: UUID,
    payload: EnvironmentPatch,
    session: AsyncSession = Depends(get_tenant_session),
):
    env = await session.get(Environment, environment_id)
    if not env:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Environment not found")
    fields_set = payload.model_dump(exclude_unset=True)
    if "requires_approval" in fields_set and payload.requires_approval is not None:
        env.requires_approval = payload.requires_approval
    if "config" in fields_set and payload.config is not None:
        env.config = payload.config
    if "server_profile_id" in fields_set:
        env.server_profile_id = payload.server_profile_id
    await session.flush()
    return env


# -------- Deployments --------


class DeploymentIn(BaseModel):
    environment_id: UUID
    build_run_id: UUID | None = None
    repository_id: UUID | None = None
    server_profile_id: UUID | None = None
    image: str | None = None
    git_ref: str | None = None
    strategy: str = "rolling"  # rolling | blue_green | canary


class DeploymentOut(BaseModel):
    id: UUID
    environment_id: UUID
    build_run_id: UUID | None
    repository_id: UUID | None
    image: str | None
    git_ref: str | None
    strategy: str
    status: str
    requested_by: UUID | None
    approved_by: UUID | None
    approved_at: datetime | None
    notes: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


class DeploymentLogsOut(BaseModel):
    id: UUID
    status: str
    logs: str | None
    notes: str | None


@router.get("/deployments", response_model=list[DeploymentOut])
async def list_deployments(
    session: AsyncSession = Depends(get_tenant_session),
):
    rows = await session.scalars(
        select(Deployment).order_by(Deployment.created_at.desc()).limit(100)
    )
    return list(rows)


@router.get("/deployments/{deployment_id}", response_model=DeploymentLogsOut)
async def get_deployment(
    deployment_id: UUID,
    session: AsyncSession = Depends(get_tenant_session),
):
    dep = await session.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deployment not found")
    return DeploymentLogsOut(
        id=dep.id, status=dep.status, logs=dep.logs, notes=dep.notes
    )


async def _enqueue_deploy(
    *,
    tenant_id: UUID,
    tenant_slug: str,
    dep: Deployment,
    env: Environment,
    repo_full_name: str | None,
    integration_id: UUID | None,
    actor_id: UUID,
    session: AsyncSession,
) -> AgentRun:
    server_profile_id = dep.server_profile_id or env.server_profile_id
    agent = AgentRun(
        agent_type="deploy",
        status="pending",
        triggered_by=actor_id,
        input_payload={
            "tenant_id": str(tenant_id),
            "tenant_slug": tenant_slug,
            "deployment_id": str(dep.id),
            "environment_name": env.name,
            "namespace": env.namespace,
            "image": dep.image,
            "git_ref": dep.git_ref,
            "strategy": dep.strategy,
            "repo_full_name": repo_full_name,
            "integration_id": str(integration_id) if integration_id else None,
            "server_profile_id": str(server_profile_id) if server_profile_id else None,
        },
    )
    session.add(agent)
    await session.flush()
    return agent


@router.post(
    "/deployments",
    response_model=DeploymentOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_role("member")],
)
async def create_deployment(
    payload: DeploymentIn,
    tenant_id: UUID = Depends(get_current_tenant_id),
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    if payload.strategy not in {"rolling", "blue_green", "canary"}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid strategy")

    env = await session.get(Environment, payload.environment_id)
    if not env:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Environment not found")

    image = payload.image
    git_ref = payload.git_ref
    repo_full_name: str | None = None
    repository_id = payload.repository_id

    if payload.build_run_id:
        br = await session.get(BuildRun, payload.build_run_id)
        if not br:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Build run not found")
        if br.status != "succeeded":
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Cannot deploy a build that has not succeeded",
            )
        git_ref = git_ref or br.git_ref
        repository_id = repository_id or br.repository_id

    if repository_id:
        repo = await session.get(Repository, repository_id)
        if repo:
            repo_full_name = repo.full_name

    initial_status = "awaiting_approval" if env.requires_approval else "pending"

    dep = Deployment(
        environment_id=env.id,
        build_run_id=payload.build_run_id,
        repository_id=repository_id,
        server_profile_id=payload.server_profile_id or env.server_profile_id,
        image=image,
        git_ref=git_ref,
        strategy=payload.strategy,
        status=initial_status,
        requested_by=actor_id,
    )
    session.add(dep)
    await session.flush()

    if env.requires_approval:
        # Wait for approval.
        return dep

    # Auto-run for non-prod.
    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
        tenant_slug = tenant.slug if tenant else ""

    from app.models.integration import Integration

    integ = await session.scalar(
        select(Integration).where(Integration.provider == "github").limit(1)
    )

    agent = await _enqueue_deploy(
        tenant_id=tenant_id,
        tenant_slug=tenant_slug,
        dep=dep,
        env=env,
        repo_full_name=repo_full_name,
        integration_id=integ.id if integ else None,
        actor_id=actor_id,
        session=session,
    )
    dep.status = "running"
    await session.flush()

    from app.workers.tasks import run_agent_task

    run_agent_task.delay(str(tenant_id), str(agent.id))
    return dep


@router.post(
    "/deployments/{deployment_id}/approve",
    response_model=DeploymentOut,
    dependencies=[require_role("admin")],
)
async def approve_deployment(
    deployment_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    dep = await session.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deployment not found")
    if dep.status != "awaiting_approval":
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Cannot approve a deployment in status {dep.status!r}",
        )

    env = await session.get(Environment, dep.environment_id)
    if not env:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Environment not found")

    repo_full_name: str | None = None
    if dep.repository_id:
        repo = await session.get(Repository, dep.repository_id)
        if repo:
            repo_full_name = repo.full_name

    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
        tenant_slug = tenant.slug if tenant else ""

    from app.models.integration import Integration

    integ = await session.scalar(
        select(Integration).where(Integration.provider == "github").limit(1)
    )

    dep.approved_by = actor_id
    dep.approved_at = datetime.now(UTC)
    dep.status = "running"
    await session.flush()

    agent = await _enqueue_deploy(
        tenant_id=tenant_id,
        tenant_slug=tenant_slug,
        dep=dep,
        env=env,
        repo_full_name=repo_full_name,
        integration_id=integ.id if integ else None,
        actor_id=actor_id,
        session=session,
    )

    from app.workers.tasks import run_agent_task

    run_agent_task.delay(str(tenant_id), str(agent.id))
    return dep


@router.post(
    "/deployments/{deployment_id}/reject",
    response_model=DeploymentOut,
    dependencies=[require_role("admin")],
)
async def reject_deployment(
    deployment_id: UUID,
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    dep = await session.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deployment not found")
    if dep.status != "awaiting_approval":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Not awaiting approval")
    dep.status = "rejected"
    dep.notes = "Rejected by admin"
    dep.approved_by = actor_id
    dep.approved_at = datetime.now(UTC)
    dep.finished_at = datetime.now(UTC)
    await session.flush()
    return dep
