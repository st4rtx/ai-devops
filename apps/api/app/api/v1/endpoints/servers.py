"""Server profiles — Docker (SSH) and external Kubernetes (kubeconfig) targets."""
from __future__ import annotations

from datetime import datetime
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
from app.models.build import Environment
from app.models.platform import Tenant
from app.models.server import ServerProfile
from app.models.tenant import AgentRun, Repository
from app.services.server_target import encrypt_field, update_health

logger = structlog.get_logger()
router = APIRouter()


# -------- Schemas --------


class ServerIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    target_kind: str  # 'docker' | 'kubeconfig'
    description: str | None = None
    # Docker
    host: str | None = None
    port: int | None = 22
    username: str | None = None
    private_key: str | None = None  # PEM
    password: str | None = None
    docker_socket: str | None = None
    # K8s
    kubeconfig: str | None = None
    k8s_namespace: str | None = None
    k8s_context: str | None = None
    extras: dict = Field(default_factory=dict)


class ServerPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    host: str | None = None
    port: int | None = None
    username: str | None = None
    private_key: str | None = None
    password: str | None = None
    docker_socket: str | None = None
    kubeconfig: str | None = None
    k8s_namespace: str | None = None
    k8s_context: str | None = None
    extras: dict | None = None


class ServerOut(BaseModel):
    id: UUID
    name: str
    target_kind: str
    description: str | None
    host: str | None
    port: int | None
    username: str | None
    docker_socket: str | None
    k8s_namespace: str | None
    k8s_context: str | None
    has_private_key: bool
    has_password: bool
    has_kubeconfig: bool
    last_health_status: str | None
    last_health_message: str | None
    last_health_at: datetime | None
    extras: dict
    created_at: datetime

    @classmethod
    def from_row(cls, p: ServerProfile) -> "ServerOut":
        return cls(
            id=p.id,
            name=p.name,
            target_kind=p.target_kind,
            description=p.description,
            host=p.host,
            port=p.port,
            username=p.username,
            docker_socket=p.docker_socket,
            k8s_namespace=p.k8s_namespace,
            k8s_context=p.k8s_context,
            has_private_key=bool(p.encrypted_private_key),
            has_password=bool(p.encrypted_password),
            has_kubeconfig=bool(p.encrypted_kubeconfig),
            last_health_status=p.last_health_status,
            last_health_message=p.last_health_message,
            last_health_at=p.last_health_at,
            extras=p.extras or {},
            created_at=p.created_at,
        )


class HealthResult(BaseModel):
    ok: bool
    message: str
    checked_at: str | None = None


class DeployServerIn(BaseModel):
    repo_full_name: str | None = None
    image: str
    git_ref: str | None = None
    app_name: str | None = None
    environment_name: str | None = None
    strategy: str = "rolling"


# -------- Helpers --------


_VALID_KINDS = {"docker", "kubeconfig"}


def _validate_payload(p: ServerIn) -> None:
    if p.target_kind not in _VALID_KINDS:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"target_kind must be one of {sorted(_VALID_KINDS)}",
        )
    if p.target_kind == "docker":
        if not p.host:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "host is required for docker"
            )
        if not p.username:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "username is required for docker"
            )
        if not (p.private_key or p.password):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "either private_key or password is required for docker",
            )
    elif p.target_kind == "kubeconfig":
        if not p.kubeconfig:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "kubeconfig is required for kubeconfig target",
            )


# -------- Endpoints --------


@router.get("/servers", response_model=list[ServerOut])
async def list_servers(
    session: AsyncSession = Depends(get_tenant_session),
):
    rows = await session.scalars(
        select(ServerProfile).order_by(ServerProfile.created_at.asc())
    )
    return [ServerOut.from_row(r) for r in rows]


@router.get("/servers/{server_id}", response_model=ServerOut)
async def get_server(
    server_id: UUID,
    session: AsyncSession = Depends(get_tenant_session),
):
    row = await session.get(ServerProfile, server_id)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Server profile not found")
    return ServerOut.from_row(row)


@router.post(
    "/servers",
    response_model=ServerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_role("admin")],
)
async def create_server(
    payload: ServerIn,
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    _validate_payload(payload)
    profile = ServerProfile(
        name=payload.name,
        target_kind=payload.target_kind,
        description=payload.description,
        host=payload.host,
        port=payload.port,
        username=payload.username,
        encrypted_private_key=encrypt_field(tenant_id, payload.private_key),
        encrypted_password=encrypt_field(tenant_id, payload.password),
        docker_socket=payload.docker_socket,
        encrypted_kubeconfig=encrypt_field(tenant_id, payload.kubeconfig),
        k8s_namespace=payload.k8s_namespace,
        k8s_context=payload.k8s_context,
        extras=payload.extras or {},
    )
    session.add(profile)
    await session.flush()
    return ServerOut.from_row(profile)


@router.patch(
    "/servers/{server_id}",
    response_model=ServerOut,
    dependencies=[require_role("admin")],
)
async def update_server(
    server_id: UUID,
    payload: ServerPatch,
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    profile = await session.get(ServerProfile, server_id)
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Server profile not found")

    fields = payload.model_dump(exclude_unset=True)
    plain = ("name", "description", "host", "port", "username", "docker_socket",
             "k8s_namespace", "k8s_context")
    for k in plain:
        if k in fields:
            setattr(profile, k, fields[k])
    if "extras" in fields and fields["extras"] is not None:
        profile.extras = fields["extras"]
    if "private_key" in fields:
        profile.encrypted_private_key = encrypt_field(tenant_id, fields["private_key"])
    if "password" in fields:
        profile.encrypted_password = encrypt_field(tenant_id, fields["password"])
    if "kubeconfig" in fields:
        profile.encrypted_kubeconfig = encrypt_field(tenant_id, fields["kubeconfig"])

    await session.flush()
    return ServerOut.from_row(profile)


@router.delete(
    "/servers/{server_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[require_role("admin")],
)
async def delete_server(
    server_id: UUID,
    session: AsyncSession = Depends(get_tenant_session),
):
    profile = await session.get(ServerProfile, server_id)
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Server profile not found")
    await session.delete(profile)
    await session.flush()
    return None


@router.post(
    "/servers/{server_id}/test",
    response_model=HealthResult,
    dependencies=[require_role("admin")],
)
async def test_server(
    server_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    profile = await session.get(ServerProfile, server_id)
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Server profile not found")
    result = await update_health(
        session=session, profile=profile, tenant_id=tenant_id
    )
    return HealthResult(**result)


@router.post(
    "/servers/{server_id}/deploy",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[require_role("admin")],
)
async def deploy_via_server(
    server_id: UUID,
    payload: DeployServerIn,
    tenant_id: UUID = Depends(get_current_tenant_id),
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    """Spawn a deploy AgentRun targeting this server profile.

    Optionally bound to an existing environment row; if no environment_name
    is supplied we still spawn the agent (without persisting a Deployment row)
    for ad-hoc one-shot deploys.
    """
    profile = await session.get(ServerProfile, server_id)
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Server profile not found")

    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
        tenant_slug = tenant.slug if tenant else ""

    repo_full_name = payload.repo_full_name
    if repo_full_name is None and payload.app_name is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Either repo_full_name or app_name is required",
        )

    namespace = (
        profile.k8s_namespace
        if profile.target_kind == "kubeconfig"
        else f"docker-ssh:{profile.host}"
    )
    env_name = payload.environment_name or f"server:{profile.name}"

    agent = AgentRun(
        agent_type="deploy",
        status="pending",
        triggered_by=actor_id,
        input_payload={
            "tenant_id": str(tenant_id),
            "tenant_slug": tenant_slug,
            "deployment_id": None,
            "environment_name": env_name,
            "namespace": namespace,
            "image": payload.image,
            "git_ref": payload.git_ref,
            "strategy": payload.strategy,
            "repo_full_name": repo_full_name,
            "integration_id": None,
            "server_profile_id": str(profile.id),
            "app_name": payload.app_name,
        },
    )
    session.add(agent)
    await session.flush()

    from app.workers.tasks import run_agent_task

    run_agent_task.delay(str(tenant_id), str(agent.id))

    return {"agent_run_id": str(agent.id), "server_profile_id": str(profile.id)}
