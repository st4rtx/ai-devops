"""Tenant provisioning: create schema and run tenant migrations."""
import re

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings

logger = structlog.get_logger()

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,58}[a-z0-9]$")


def schema_name_for(slug: str) -> str:
    if not _SLUG_RE.match(slug):
        raise ValueError(f"Invalid tenant slug: {slug!r}")
    safe = slug.replace("-", "_")
    return f"{settings.TENANT_SCHEMA_PREFIX}{safe}"


async def create_tenant_schema(session: AsyncSession, schema: str) -> None:
    """Create a tenant schema and bootstrap its tables.

    NOTE: For now we run a minimal CREATE TABLE script. In production this should
    be replaced with running Alembic migrations against the new schema.
    """
    if not schema.startswith(settings.TENANT_SCHEMA_PREFIX):
        raise ValueError(f"Refusing to create non-tenant schema: {schema!r}")

    logger.info("provisioning_tenant_schema", schema=schema)
    await session.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
    await session.execute(text(f'SET search_path TO "{schema}"'))
    await session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id UUID PRIMARY KEY,
                name VARCHAR(120) NOT NULL,
                slug VARCHAR(120) NOT NULL UNIQUE,
                description TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS repositories (
                id UUID PRIMARY KEY,
                project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                provider VARCHAR(40) NOT NULL,
                external_id VARCHAR(120) NOT NULL,
                full_name VARCHAR(255) NOT NULL,
                default_branch VARCHAR(120) NOT NULL DEFAULT 'main',
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS pipelines (
                id UUID PRIMARY KEY,
                project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                name VARCHAR(120) NOT NULL,
                spec JSONB NOT NULL DEFAULT '{}'::jsonb,
                status VARCHAR(40) NOT NULL DEFAULT 'idle',
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS agent_runs (
                id UUID PRIMARY KEY,
                agent_type VARCHAR(80) NOT NULL,
                status VARCHAR(40) NOT NULL DEFAULT 'pending',
                triggered_by UUID,
                input_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                output_payload JSONB,
                error TEXT,
                started_at TIMESTAMPTZ,
                finished_at TIMESTAMPTZ,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS ix_agent_runs_type ON agent_runs (agent_type);
            CREATE TABLE IF NOT EXISTS audit_logs (
                id UUID PRIMARY KEY,
                actor_id UUID,
                action VARCHAR(120) NOT NULL,
                resource_type VARCHAR(80) NOT NULL,
                resource_id VARCHAR(120),
                payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS ix_audit_logs_action ON audit_logs (action);
            """
        )
    )
