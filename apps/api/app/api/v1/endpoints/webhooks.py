"""Public webhook endpoints — NOT behind tenant auth."""
from __future__ import annotations

from uuid import UUID

import structlog
from fastapi import APIRouter, Header, HTTPException, Query, Request, status
from sqlalchemy import select

from app.core.config import settings
from app.core.secrets import hmac_verify
from app.db.session import session_scope
from app.models.platform import Tenant
from app.models.tenant import AgentRun, Repository

logger = structlog.get_logger()
router = APIRouter()


@router.post("/github")
async def github_webhook(
    request: Request,
    tenant_id: UUID = Query(...),
    repository_id: UUID = Query(...),
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
    x_github_event: str | None = Header(default=None, alias="X-GitHub-Event"),
):
    body = await request.body()
    if not x_hub_signature_256 or not x_hub_signature_256.startswith("sha256="):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing signature")
    sig = x_hub_signature_256.removeprefix("sha256=")
    if not hmac_verify(body, settings.GITHUB_WEBHOOK_SECRET, sig):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad signature")

    payload = await request.json()
    if x_github_event != "pull_request":
        return {"ignored": x_github_event}

    action = payload.get("action")
    if action not in {"opened", "synchronize", "reopened", "ready_for_review"}:
        return {"ignored_action": action}

    pr = payload["pull_request"]
    repo_full_name = payload["repository"]["full_name"]

    # Resolve tenant + repo
    async with session_scope(tenant_schema=None) as plat:
        tenant = await plat.scalar(select(Tenant).where(Tenant.id == tenant_id))
        if not tenant:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
        schema = tenant.schema_name
        tenant_slug = tenant.slug

    async with session_scope(tenant_schema=schema) as session:
        repo = await session.get(Repository, repository_id)
        if not repo:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Repository not found")

        # Find the integration for this repo's owner.
        from app.models.integration import Integration

        owner_login = repo_full_name.split("/")[0]
        integ = await session.scalar(
            select(Integration).where(
                Integration.provider == "github",
                Integration.external_account_login == owner_login,
            )
        )
        if not integ:
            integ = await session.scalar(
                select(Integration).where(Integration.provider == "github").limit(1)
            )
        if not integ:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "No GitHub integration")

        review_run = AgentRun(
            agent_type="code_review",
            status="pending",
            input_payload={
                "integration_id": str(integ.id),
                "repository_id": str(repo.id),
                "repo_full_name": repo_full_name,
                "pr_number": pr["number"],
                "pr_title": pr["title"],
                "pr_url": pr["html_url"],
                "head_sha": pr["head"]["sha"],
            },
        )
        session.add(review_run)
        await session.flush()
        review_run_id = str(review_run.id)

        # Also kick off a build+test for the PR head.
        from app.models.build import BuildRun

        build_row = BuildRun(
            repository_id=repo.id,
            git_ref=pr["head"]["ref"],
            pr_number=pr["number"],
            status="pending",
        )
        session.add(build_row)
        await session.flush()

        build_run = AgentRun(
            agent_type="build_test",
            status="pending",
            input_payload={
                "tenant_slug": tenant_slug,
                "repository_id": str(repo.id),
                "repo_full_name": repo_full_name,
                "git_ref": pr["head"]["ref"],
                "integration_id": str(integ.id),
                "build_run_id": str(build_row.id),
            },
        )
        session.add(build_run)
        await session.flush()
        build_row.agent_run_id = build_run.id
        await session.flush()
        build_run_id = str(build_run.id)

    # Enqueue Celery tasks (review + build).
    from app.workers.tasks import run_agent_task

    run_agent_task.delay(str(tenant_id), review_run_id)
    run_agent_task.delay(str(tenant_id), build_run_id)
    return {"queued": [review_run_id, build_run_id]}
