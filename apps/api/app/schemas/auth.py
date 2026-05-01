"""Pydantic schemas for auth endpoints."""
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)
    company_slug: str = Field(min_length=2, max_length=60, pattern=r"^[a-z0-9-]+$")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    tenant_slug: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: UUID | None = None
    tenant_slug: str | None = None


class MeResponse(BaseModel):
    user_id: UUID
    email: EmailStr
    full_name: str | None
    tenant_id: UUID | None
    tenant_slug: str | None
    roles: list[str]
