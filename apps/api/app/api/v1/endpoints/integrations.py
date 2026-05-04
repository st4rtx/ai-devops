"""GitHub integration endpoints (OAuth + repository linking)."""
from __future__ import annotations

from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import (
    get_current_tenant_id,
    get_current_user_id,
    get_tenant_session,
)
from app.core.config import settings
from app.core.secrets import encrypt_for_tenant
from app.integrations.github_client import GitHubClient
from app.integrations.github_oauth import build_authorize_url, exchange_code, new_state
from app.models.integration import Integration
from app.models.tenant import Project, Repository

logger = structlog.get_logger()
router = APIRouter()

# In-memory state store; for prod move to Redis with short TTL.
_STATES: dict[str, str] = {}


@router.get("/github/authorize")
async def github_authorize(tenant_id: UUID = Depends(get_current_tenant_id)):
    state = new_state()
    _STATES[state] = str(tenant_id)
    return {"url": build_authorize_url(state), "state": state}


class GithubCallback(BaseModel):
    code: str
    state: str


@router.post("/github/callback")
async def github_callback(
    payload: GithubCallback,
    user_id: UUID = Depends(get_current_user_id),
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    if _STATES.pop(payload.state, None) != str(tenant_id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid OAuth state")

    token_data = await exchange_code(payload.code)
    access_token = token_data.get("access_token")
    if not access_token:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No access token returned")

    me = await GitHubClient(access_token).get_user()

    enc = encrypt_for_tenant(tenant_id, access_token)
    enc_refresh = (
        encrypt_for_tenant(tenant_id, token_data["refresh_token"])
        if token_data.get("refresh_token")
        else None
    )

    existing = await session.scalar(
        select(Integration).where(
            Integration.provider == "github",
            Integration.external_account_id == str(me["id"]),
        )
    )
    if existing:
        existing.encrypted_access_token = enc
        existing.encrypted_refresh_token = enc_refresh
        existing.scopes = (token_data.get("scope") or "").split(",")
        existing.installed_by = user_id
        integ = existing
    else:
        integ = Integration(
            provider="github",
            external_account_id=str(me["id"]),
            external_account_login=me["login"],
            encrypted_access_token=enc,
            encrypted_refresh_token=enc_refresh,
            scopes=(token_data.get("scope") or "").split(","),
            installed_by=user_id,
            metadata_json={"avatar_url": me.get("avatar_url"), "name": me.get("name")},
        )
        session.add(integ)
        await session.flush()

    return {
        "id": str(integ.id),
        "login": integ.external_account_login,
        "scopes": integ.scopes,
    }


@router.get("/github")
async def list_github_integrations(session: AsyncSession = Depends(get_tenant_session)):
    rows = await session.scalars(
        select(Integration).where(Integration.provider == "github")
    )
    return [
        {
            "id": str(r.id),
            "login": r.external_account_login,
            "metadata": r.metadata_json,
            "scopes": r.scopes,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/github/{integration_id}/repos")
async def list_repos(
    integration_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    from app.core.secrets import decrypt_for_tenant

    integ = await session.get(Integration, integration_id)
    if not integ:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Integration not found")
    token = decrypt_for_tenant(tenant_id, integ.encrypted_access_token)
    repos = await GitHubClient(token).list_repos()
    return [
        {
            "external_id": str(r["id"]),
            "full_name": r["full_name"],
            "private": r["private"],
            "default_branch": r.get("default_branch", "main"),
            "description": r.get("description"),
        }
        for r in repos
    ]


class LinkRepo(BaseModel):
    integration_id: UUID
    project_slug: str
    project_name: str | None = None
    external_id: str
    full_name: str
    default_branch: str = "main"


@router.post("/github/link", status_code=status.HTTP_201_CREATED)
async def link_repo(
    payload: LinkRepo,
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    """Link a GitHub repo to a project, ensuring the project exists, and install a webhook."""
    from app.core.secrets import decrypt_for_tenant

    project = await session.scalar(
        select(Project).where(Project.slug == payload.project_slug)
    )
    if not project:
        project = Project(
            slug=payload.project_slug,
            name=payload.project_name or payload.project_slug,
        )
        session.add(project)
        await session.flush()

    existing = await session.scalar(
        select(Repository).where(
            Repository.provider == "github",
            Repository.external_id == payload.external_id,
        )
    )
    if existing:
        repo = existing
    else:
        repo = Repository(
            project_id=project.id,
            provider="github",
            external_id=payload.external_id,
            full_name=payload.full_name,
            default_branch=payload.default_branch,
        )
        session.add(repo)
        await session.flush()

    # Try to install webhook; failure is non-fatal but reported.
    integ = await session.get(Integration, payload.integration_id)
    if not integ:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Integration not found")
    webhook_status = "skipped"
    webhook_url = (
        f"{settings.APP_PUBLIC_URL}/api/v1/webhooks/github"
        f"?tenant_id={tenant_id}&repository_id={repo.id}"
    )
    try:
        token = decrypt_for_tenant(tenant_id, integ.encrypted_access_token)
        await GitHubClient(token).create_repo_webhook(
            payload.full_name, webhook_url, settings.GITHUB_WEBHOOK_SECRET
        )
        webhook_status = "installed"
    except Exception as exc:  # noqa: BLE001
        logger.warning("webhook_install_failed", error=str(exc))
        webhook_status = f"failed: {exc}"

    return {
        "repository_id": str(repo.id),
        "project_id": str(project.id),
        "webhook": webhook_status,
        "webhook_url": webhook_url,
    }
