"""Project CRUD endpoints (tenant-scoped)."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_tenant_session
from app.models.tenant import Project

router = APIRouter()


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(min_length=1, max_length=120, pattern=r"^[a-z0-9-]+$")
    description: str | None = None


class ProjectOut(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None = None

    class Config:
        from_attributes = True


@router.get("", response_model=list[ProjectOut])
async def list_projects(session: AsyncSession = Depends(get_tenant_session)):
    result = await session.scalars(select(Project).order_by(Project.created_at.desc()))
    return list(result)


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    session: AsyncSession = Depends(get_tenant_session),
):
    existing = await session.scalar(select(Project).where(Project.slug == payload.slug))
    if existing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Slug already exists")
    project = Project(**payload.model_dump())
    session.add(project)
    await session.flush()
    return project
