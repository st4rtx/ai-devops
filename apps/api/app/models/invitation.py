"""Tenant invitation model — lives in the platform schema."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPKMixin
from app.models.platform import PLATFORM_SCHEMA


class Invitation(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "invitations"
    __table_args__ = (
        UniqueConstraint("tenant_id", "email", name="uq_tenant_invite_email"),
        {"schema": PLATFORM_SCHEMA},
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PgUUID(as_uuid=True),
        ForeignKey(f"{PLATFORM_SCHEMA}.tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="member")
    token: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    invited_by: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
