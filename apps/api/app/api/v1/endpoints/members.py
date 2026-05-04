"""Tenant member management + invitations."""
from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import (
    get_current_tenant_id,
    get_current_user_id,
    get_platform_session,
)
from app.core.rbac import ROLES, require_role
from app.core.security import hash_password
from app.models.invitation import Invitation
from app.models.platform import Tenant, TenantMembership, User

router = APIRouter()


class MemberOut(BaseModel):
    user_id: UUID
    email: str
    full_name: str | None
    role: str

    class Config:
        from_attributes = True


class InviteCreate(BaseModel):
    email: EmailStr
    role: str = "member"


class InviteOut(BaseModel):
    id: UUID
    email: EmailStr
    role: str
    token: str
    expires_at: datetime
    accepted_at: datetime | None

    class Config:
        from_attributes = True


class AcceptInvite(BaseModel):
    token: str
    password: str
    full_name: str | None = None


class RoleUpdate(BaseModel):
    role: str


@router.get("", response_model=list[MemberOut])
async def list_members(
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_platform_session),
):
    rows = await session.execute(
        select(TenantMembership, User)
        .join(User, User.id == TenantMembership.user_id)
        .where(TenantMembership.tenant_id == tenant_id)
        .order_by(User.email.asc())
    )
    out = []
    for membership, user in rows:
        out.append(
            MemberOut(
                user_id=user.id,
                email=user.email,
                full_name=user.full_name,
                role=membership.role,
            )
        )
    return out


@router.patch("/{user_id}/role", dependencies=[require_role("admin")])
async def update_role(
    user_id: UUID,
    payload: RoleUpdate,
    tenant_id: UUID = Depends(get_current_tenant_id),
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_platform_session),
):
    if payload.role not in ROLES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid role")
    membership = await session.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == user_id,
        )
    )
    if not membership:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")
    if membership.role == "owner" and payload.role != "owner":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot demote the owner")
    membership.role = payload.role
    return {"user_id": str(user_id), "role": membership.role}


@router.delete("/{user_id}", dependencies=[require_role("admin")])
async def remove_member(
    user_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_platform_session),
):
    membership = await session.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == user_id,
        )
    )
    if not membership:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")
    if membership.role == "owner":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot remove owner")
    await session.delete(membership)
    return {"removed": True}


# ----------------- Invitations -----------------


invitation_router = APIRouter()


@invitation_router.get("", response_model=list[InviteOut])
async def list_invitations(
    tenant_id: UUID = Depends(get_current_tenant_id),
    session: AsyncSession = Depends(get_platform_session),
):
    rows = await session.scalars(
        select(Invitation).where(Invitation.tenant_id == tenant_id).order_by(
            Invitation.created_at.desc()
        )
    )
    return list(rows)


@invitation_router.post(
    "",
    response_model=InviteOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_role("admin")],
)
async def create_invitation(
    payload: InviteCreate,
    tenant_id: UUID = Depends(get_current_tenant_id),
    actor_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_platform_session),
):
    if payload.role not in ROLES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid role")

    existing = await session.scalar(
        select(Invitation).where(
            Invitation.tenant_id == tenant_id,
            Invitation.email == payload.email,
            Invitation.accepted_at.is_(None),
        )
    )
    if existing and existing.expires_at > datetime.now(UTC):
        return existing

    inv = Invitation(
        tenant_id=tenant_id,
        email=payload.email,
        role=payload.role,
        token=secrets.token_urlsafe(32),
        invited_by=actor_id,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    session.add(inv)
    await session.flush()
    return inv


@invitation_router.post("/accept", status_code=status.HTTP_201_CREATED)
async def accept_invitation(
    payload: AcceptInvite,
    session: AsyncSession = Depends(get_platform_session),
):
    inv = await session.scalar(select(Invitation).where(Invitation.token == payload.token))
    if not inv or inv.accepted_at is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid invitation")
    if inv.expires_at < datetime.now(UTC):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invitation expired")

    user = await session.scalar(select(User).where(User.email == inv.email))
    if not user:
        if not payload.password or len(payload.password) < 8:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Password required (>=8 chars)")
        user = User(
            email=inv.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
        )
        session.add(user)
        await session.flush()

    existing_membership = await session.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == inv.tenant_id,
            TenantMembership.user_id == user.id,
        )
    )
    if not existing_membership:
        session.add(
            TenantMembership(tenant_id=inv.tenant_id, user_id=user.id, role=inv.role)
        )

    inv.accepted_at = datetime.now(UTC)
    await session.flush()
    return {"tenant_id": str(inv.tenant_id), "role": inv.role}
