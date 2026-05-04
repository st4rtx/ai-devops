"""Tenant-scoped observability models."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPKMixin


class Alert(Base, UUIDPKMixin, TimestampMixin):
    """An ingested alert from Prometheus / external watchdog."""

    __tablename__ = "alerts"

    fingerprint: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(40), nullable=False, default="warning")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="firing")
    summary: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    labels: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    annotations: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    incident_id: Mapped[UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey("incidents.id", ondelete="SET NULL")
    )


class Runbook(Base, UUIDPKMixin, TimestampMixin):
    """Tenant-defined runbook — series of shell steps the IncidentAgent runs."""

    __tablename__ = "runbooks"

    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    # match: dict of label key -> regex; alert matches if all keys match.
    match: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    # steps: list of {name, command, image?}.
    steps: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    auto_run: Mapped[bool] = mapped_column(default=False, nullable=False)


class Incident(Base, UUIDPKMixin, TimestampMixin):
    """An incident — typically owned by one or more correlated alerts."""

    __tablename__ = "incidents"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    severity: Mapped[str] = mapped_column(String(40), nullable=False, default="warning")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="open")
    summary: Mapped[str | None] = mapped_column(Text)
    runbook_id: Mapped[UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey("runbooks.id", ondelete="SET NULL")
    )
    runbook_status: Mapped[str | None] = mapped_column(String(40))
    runbook_logs: Mapped[str | None] = mapped_column(Text)
    timeline: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    github_issue_url: Mapped[str | None] = mapped_column(String(512))
    opened_by: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    acknowledged_by: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    resolved_by: Mapped[UUID | None] = mapped_column(PgUUID(as_uuid=True))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
