"""Tenant-scoped integration models (per-tenant external service connections)."""
from uuid import UUID

from sqlalchemy import JSON, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPKMixin


class Integration(Base, UUIDPKMixin, TimestampMixin):
    """Connection to an external provider (github, gitlab, ...)."""

    __tablename__ = "integrations"
    __table_args__ = (
        UniqueConstraint("provider", "external_account_id", name="uq_provider_account"),
    )

    provider: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    external_account_id: Mapped[str] = mapped_column(String(120), nullable=False)
    external_account_login: Mapped[str] = mapped_column(String(120), nullable=False)
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text)
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    installed_by: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))


class PullRequestReview(Base, UUIDPKMixin, TimestampMixin):
    """One row per AI review of a PR."""

    __tablename__ = "pull_request_reviews"

    repository_id: Mapped[UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False
    )
    pr_number: Mapped[int] = mapped_column(nullable=False)
    pr_title: Mapped[str] = mapped_column(String(512), nullable=False)
    pr_url: Mapped[str] = mapped_column(String(512), nullable=False)
    head_sha: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    findings: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    score: Mapped[int | None]
    agent_run_id: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    posted_comment_url: Mapped[str | None] = mapped_column(String(512))
