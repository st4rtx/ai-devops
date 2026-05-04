"""PR review listing endpoints (tenant-scoped)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_tenant_session
from app.models.integration import PullRequestReview

router = APIRouter()


class ReviewOut(BaseModel):
    id: UUID
    repository_id: UUID
    pr_number: int
    pr_title: str
    pr_url: str
    status: str
    summary: str | None
    score: int | None
    findings: list
    posted_comment_url: str | None
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("", response_model=list[ReviewOut])
async def list_reviews(session: AsyncSession = Depends(get_tenant_session)):
    rows = await session.scalars(
        select(PullRequestReview)
        .order_by(PullRequestReview.created_at.desc())
        .limit(100)
    )
    return list(rows)


@router.get("/{review_id}", response_model=ReviewOut)
async def get_review(review_id: UUID, session: AsyncSession = Depends(get_tenant_session)):
    row = await session.get(PullRequestReview, review_id)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")
    return row
