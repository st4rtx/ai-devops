"""Tenant-scoped build/test/deploy models."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPKMixin


class BuildRun(Base, UUIDPKMixin, TimestampMixin):
    """A single build+test execution against a repo at a ref."""

    __tablename__ = "build_runs"

    repository_id: Mapped[UUID] = mapped_column(
        PgUUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
    )
    git_ref: Mapped[str] = mapped_column(String(255), nullable=False, default="main")
    pr_number: Mapped[int | None] = mapped_column(Integer)
    triggered_by: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    language: Mapped[str | None] = mapped_column(String(40))
    summary: Mapped[str | None] = mapped_column(Text)
    build_exit_code: Mapped[int | None] = mapped_column(Integer)
    test_exit_code: Mapped[int | None] = mapped_column(Integer)
    tests_passed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tests_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    build_logs: Mapped[str | None] = mapped_column(Text)
    test_logs: Mapped[str | None] = mapped_column(Text)
    agent_run_id: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Environment(Base, UUIDPKMixin, TimestampMixin):
    """A target deployment environment (dev / staging / prod)."""

    __tablename__ = "environments"

    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False, default="dev")
    namespace: Mapped[str] = mapped_column(String(120), nullable=False)
    requires_approval: Mapped[bool] = mapped_column(default=False, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    server_profile_id: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))


class Deployment(Base, UUIDPKMixin, TimestampMixin):
    """A deployment of a build artifact to an environment."""

    __tablename__ = "deployments"

    environment_id: Mapped[UUID] = mapped_column(
        PgUUID(as_uuid=True),
        ForeignKey("environments.id", ondelete="CASCADE"),
        nullable=False,
    )
    build_run_id: Mapped[UUID | None] = mapped_column(
        PgUUID(as_uuid=True),
        ForeignKey("build_runs.id", ondelete="SET NULL"),
    )
    repository_id: Mapped[UUID | None] = mapped_column(
        PgUUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="SET NULL"),
    )
    server_profile_id: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    image: Mapped[str | None] = mapped_column(String(255))
    git_ref: Mapped[str | None] = mapped_column(String(255))
    strategy: Mapped[str] = mapped_column(String(40), default="rolling", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    requested_by: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    approved_by: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    logs: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
