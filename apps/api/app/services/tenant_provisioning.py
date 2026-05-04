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
            CREATE TABLE IF NOT EXISTS integrations (
                id UUID PRIMARY KEY,
                provider VARCHAR(40) NOT NULL,
                external_account_id VARCHAR(120) NOT NULL,
                external_account_login VARCHAR(120) NOT NULL,
                encrypted_access_token TEXT NOT NULL,
                encrypted_refresh_token TEXT,
                scopes JSONB NOT NULL DEFAULT '[]'::jsonb,
                metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
                installed_by UUID,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                CONSTRAINT uq_provider_account UNIQUE (provider, external_account_id)
            );
            CREATE INDEX IF NOT EXISTS ix_integrations_provider ON integrations (provider);
            CREATE TABLE IF NOT EXISTS pull_request_reviews (
                id UUID PRIMARY KEY,
                repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                pr_number INTEGER NOT NULL,
                pr_title VARCHAR(512) NOT NULL,
                pr_url VARCHAR(512) NOT NULL,
                head_sha VARCHAR(80) NOT NULL,
                status VARCHAR(40) NOT NULL DEFAULT 'pending',
                summary TEXT,
                findings JSONB NOT NULL DEFAULT '[]'::jsonb,
                score INTEGER,
                agent_run_id UUID,
                posted_comment_url VARCHAR(512),
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS ix_pr_reviews_repo ON pull_request_reviews (repository_id);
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
            CREATE TABLE IF NOT EXISTS build_runs (
                id UUID PRIMARY KEY,
                repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                git_ref VARCHAR(255) NOT NULL DEFAULT 'main',
                pr_number INTEGER,
                triggered_by UUID,
                status VARCHAR(40) NOT NULL DEFAULT 'pending',
                language VARCHAR(40),
                summary TEXT,
                build_exit_code INTEGER,
                test_exit_code INTEGER,
                tests_passed INTEGER NOT NULL DEFAULT 0,
                tests_failed INTEGER NOT NULL DEFAULT 0,
                build_logs TEXT,
                test_logs TEXT,
                agent_run_id UUID,
                started_at TIMESTAMPTZ,
                finished_at TIMESTAMPTZ,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS ix_build_runs_repo ON build_runs (repository_id);
            CREATE TABLE IF NOT EXISTS environments (
                id UUID PRIMARY KEY,
                name VARCHAR(80) NOT NULL UNIQUE,
                kind VARCHAR(40) NOT NULL DEFAULT 'dev',
                namespace VARCHAR(120) NOT NULL,
                requires_approval BOOLEAN NOT NULL DEFAULT FALSE,
                config JSONB NOT NULL DEFAULT '{}'::jsonb,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS deployments (
                id UUID PRIMARY KEY,
                environment_id UUID NOT NULL REFERENCES environments(id) ON DELETE CASCADE,
                build_run_id UUID REFERENCES build_runs(id) ON DELETE SET NULL,
                repository_id UUID REFERENCES repositories(id) ON DELETE SET NULL,
                server_profile_id UUID,
                image VARCHAR(255),
                git_ref VARCHAR(255),
                strategy VARCHAR(40) NOT NULL DEFAULT 'rolling',
                status VARCHAR(40) NOT NULL DEFAULT 'pending',
                requested_by UUID,
                approved_by UUID,
                approved_at TIMESTAMPTZ,
                logs TEXT,
                notes TEXT,
                started_at TIMESTAMPTZ,
                finished_at TIMESTAMPTZ,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS ix_deployments_env ON deployments (environment_id);
            ALTER TABLE deployments ADD COLUMN IF NOT EXISTS server_profile_id UUID;
            CREATE TABLE IF NOT EXISTS runbooks (
                id UUID PRIMARY KEY,
                name VARCHAR(120) NOT NULL UNIQUE,
                description TEXT,
                match JSONB NOT NULL DEFAULT '{}'::jsonb,
                steps JSONB NOT NULL DEFAULT '[]'::jsonb,
                auto_run BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS incidents (
                id UUID PRIMARY KEY,
                title VARCHAR(255) NOT NULL,
                severity VARCHAR(40) NOT NULL DEFAULT 'warning',
                status VARCHAR(40) NOT NULL DEFAULT 'open',
                summary TEXT,
                runbook_id UUID REFERENCES runbooks(id) ON DELETE SET NULL,
                runbook_status VARCHAR(40),
                runbook_logs TEXT,
                timeline JSONB NOT NULL DEFAULT '[]'::jsonb,
                github_issue_url VARCHAR(512),
                opened_by UUID,
                acknowledged_by UUID,
                resolved_by UUID,
                acknowledged_at TIMESTAMPTZ,
                resolved_at TIMESTAMPTZ,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS ix_incidents_status ON incidents (status);
            CREATE TABLE IF NOT EXISTS alerts (
                id UUID PRIMARY KEY,
                fingerprint VARCHAR(255) NOT NULL UNIQUE,
                name VARCHAR(255) NOT NULL,
                severity VARCHAR(40) NOT NULL DEFAULT 'warning',
                status VARCHAR(40) NOT NULL DEFAULT 'firing',
                summary TEXT,
                description TEXT,
                labels JSONB NOT NULL DEFAULT '{}'::jsonb,
                annotations JSONB NOT NULL DEFAULT '{}'::jsonb,
                starts_at TIMESTAMPTZ,
                resolved_at TIMESTAMPTZ,
                incident_id UUID REFERENCES incidents(id) ON DELETE SET NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS ix_alerts_name ON alerts (name);
            CREATE INDEX IF NOT EXISTS ix_alerts_fingerprint ON alerts (fingerprint);
            CREATE TABLE IF NOT EXISTS usage_events (
                id UUID PRIMARY KEY,
                kind VARCHAR(60) NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                actor_id UUID,
                occurred_at TIMESTAMPTZ NOT NULL,
                payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS ix_usage_events_kind ON usage_events (kind);
            CREATE INDEX IF NOT EXISTS ix_usage_events_occurred_at ON usage_events (occurred_at);
            CREATE TABLE IF NOT EXISTS server_profiles (
                id UUID PRIMARY KEY,
                name VARCHAR(120) NOT NULL,
                target_kind VARCHAR(40) NOT NULL,
                description TEXT,
                host VARCHAR(255),
                port INTEGER,
                username VARCHAR(120),
                encrypted_private_key TEXT,
                encrypted_password TEXT,
                docker_socket VARCHAR(255),
                encrypted_kubeconfig TEXT,
                k8s_namespace VARCHAR(80),
                k8s_context VARCHAR(120),
                extras JSONB NOT NULL DEFAULT '{}'::jsonb,
                last_health_status VARCHAR(40),
                last_health_message TEXT,
                last_health_at TIMESTAMPTZ,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS ix_server_profiles_kind ON server_profiles (target_kind);
            ALTER TABLE environments ADD COLUMN IF NOT EXISTS server_profile_id UUID;
            """
        )
    )
