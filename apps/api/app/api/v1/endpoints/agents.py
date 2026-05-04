"""Agent run endpoints (tenant-scoped)."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_tenant_id, get_current_user_id, get_tenant_session
from app.models.tenant import AgentRun
from app.schemas.agent import AgentRunCreate, AgentRunResponse

router = APIRouter()

SUPPORTED_AGENTS = {
    "planner",
    "coder",
    "build_test",
    "release",
    "deploy",
    "operate",
    "monitor",
    "feedback",
    "code_review",
    "security",
    "docs",
    "cost",
    "incident",
}


@router.post("/runs", response_model=AgentRunResponse, status_code=status.HTTP_201_CREATED)
async def create_run(
    payload: AgentRunCreate,
    user_id: UUID = Depends(get_current_user_id),
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_tenant_session),
):
    if payload.agent_type not in SUPPORTED_AGENTS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown agent type")

    run = AgentRun(
        agent_type=payload.agent_type,
        status="pending",
        triggered_by=user_id,
        input_payload=payload.input_payload,
    )
    session.add(run)
    await session.flush()
    run_id = run.id

    # Enqueue Celery task. Import locally to avoid circular import at startup.
    try:
        from app.workers.tasks import run_agent_task

        run_agent_task.delay(str(tenant_id), str(run_id))
    except Exception:  # noqa: BLE001
        # If broker unreachable, still return the row so UI shows pending.
        pass
    return run


@router.get("/runs", response_model=list[AgentRunResponse])
async def list_runs(session: AsyncSession = Depends(get_tenant_session)):
    rows = await session.scalars(select(AgentRun).order_by(AgentRun.created_at.desc()).limit(50))
    return list(rows)


@router.get("/runs/{run_id}", response_model=AgentRunResponse)
async def get_run(run_id: UUID, session: AsyncSession = Depends(get_tenant_session)):
    run = await session.get(AgentRun, run_id)
    if not run:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found")
    return run
