"""Auth endpoints."""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user_id, get_platform_session
from app.schemas.auth import LoginRequest, MeResponse, RegisterRequest, TokenResponse
from app.services.auth_service import AuthError, login, register_company

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    session: AsyncSession = Depends(get_platform_session),
) -> TokenResponse:
    try:
        return await register_company(session, payload)
    except AuthError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/login", response_model=TokenResponse)
async def login_endpoint(
    payload: LoginRequest,
    session: AsyncSession = Depends(get_platform_session),
) -> TokenResponse:
    try:
        return await login(session, payload)
    except AuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc


@router.get("/me", response_model=MeResponse)
async def me(
    request: Request,
    user_id=Depends(get_current_user_id),
    session: AsyncSession = Depends(get_platform_session),
) -> MeResponse:
    from sqlalchemy import select

    from app.models.platform import Tenant, User

    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    tenant_id = getattr(request.state, "tenant_id", None)
    tenant_slug = None
    if tenant_id:
        tenant = await session.scalar(select(Tenant).where(Tenant.id == tenant_id))
        tenant_slug = tenant.slug if tenant else None

    return MeResponse(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        tenant_id=tenant_id,
        tenant_slug=tenant_slug,
        roles=getattr(request.state, "roles", []),
    )
