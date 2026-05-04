"""Helper for turning a ServerProfile row into a typed connector target."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.secrets import decrypt_for_tenant, encrypt_for_tenant
from app.integrations.targets import kubeconfig as kc
from app.integrations.targets import ssh_docker as sd
from app.models.server import ServerProfile

logger = structlog.get_logger()


def encrypt_field(tenant_id: UUID | str, value: str | None) -> str | None:
    if value is None or value == "":
        return None
    return encrypt_for_tenant(tenant_id, value)


def to_ssh_target(profile: ServerProfile, tenant_id: UUID | str) -> sd.SSHTarget:
    pkey = (
        decrypt_for_tenant(tenant_id, profile.encrypted_private_key)
        if profile.encrypted_private_key
        else None
    )
    pwd = (
        decrypt_for_tenant(tenant_id, profile.encrypted_password)
        if profile.encrypted_password
        else None
    )
    return sd.SSHTarget(
        host=profile.host or "",
        username=profile.username or "root",
        port=profile.port or 22,
        private_key=pkey,
        password=pwd,
        docker_socket=profile.docker_socket,
    )


def to_k8s_target(profile: ServerProfile, tenant_id: UUID | str) -> kc.K8sTarget:
    if not profile.encrypted_kubeconfig:
        raise ValueError("Profile has no kubeconfig")
    return kc.K8sTarget(
        kubeconfig=decrypt_for_tenant(tenant_id, profile.encrypted_kubeconfig),
        context=profile.k8s_context,
        namespace=profile.k8s_namespace,
    )


async def health_check(profile: ServerProfile, tenant_id: UUID | str) -> dict[str, Any]:
    """Run a target-specific health probe and return a structured result."""
    started = datetime.now(UTC)
    try:
        if profile.target_kind == "docker":
            res = await sd.health_check(to_ssh_target(profile, tenant_id))
            ok = res.ok
            message = res.combined.strip()
        elif profile.target_kind == "kubeconfig":
            res = await kc.health_check(to_k8s_target(profile, tenant_id))
            ok = res.ok
            message = res.combined.strip()
        else:
            return {"ok": False, "message": f"Unknown target_kind {profile.target_kind!r}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": str(exc)}

    return {
        "ok": ok,
        "message": message[:2000],
        "checked_at": started.isoformat(),
    }


async def update_health(
    *,
    session: AsyncSession,
    profile: ServerProfile,
    tenant_id: UUID | str,
) -> dict[str, Any]:
    result = await health_check(profile, tenant_id)
    profile.last_health_status = "healthy" if result.get("ok") else "unhealthy"
    profile.last_health_message = result.get("message", "")[:2000]
    profile.last_health_at = datetime.now(UTC)
    await session.flush()
    return result


async def get_profile(
    session: AsyncSession, profile_id: UUID
) -> ServerProfile | None:
    return await session.scalar(
        select(ServerProfile).where(ServerProfile.id == profile_id)
    )
