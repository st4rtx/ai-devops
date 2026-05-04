"""ServerProfile — a tenant-owned deployment target.

target_kind:
  - 'docker' : SSH into a remote Docker host and run `docker compose` / `docker run`
  - 'kubeconfig' : connect to an external Kubernetes cluster via a stored kubeconfig

All credentials are stored encrypted with the tenant's Fernet key.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPKMixin


class ServerProfile(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "server_profiles"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    target_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    # SSH/Docker fields
    host: Mapped[str | None] = mapped_column(String(255))
    port: Mapped[int | None] = mapped_column()
    username: Mapped[str | None] = mapped_column(String(120))
    encrypted_private_key: Mapped[str | None] = mapped_column(Text)
    encrypted_password: Mapped[str | None] = mapped_column(Text)
    docker_socket: Mapped[str | None] = mapped_column(String(255))

    # K8s fields
    encrypted_kubeconfig: Mapped[str | None] = mapped_column(Text)
    k8s_namespace: Mapped[str | None] = mapped_column(String(80))
    k8s_context: Mapped[str | None] = mapped_column(String(120))

    # Misc
    extras: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    last_health_status: Mapped[str | None] = mapped_column(String(40))
    last_health_message: Mapped[str | None] = mapped_column(Text)
    last_health_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
