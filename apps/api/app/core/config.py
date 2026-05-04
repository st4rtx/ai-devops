"""Centralized application configuration."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    # Database
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/aidevops"
    )
    DATABASE_URL_SYNC: str = (
        "postgresql+psycopg2://postgres:postgres@localhost:5432/aidevops"
    )
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Auth
    JWT_SECRET: str = Field(default="change-me-in-production")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # Object storage
    S3_ENDPOINT: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_REGION: str = "us-east-1"

    # LLM providers
    OPENAI_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None
    DEFAULT_LLM_MODEL: str = "gpt-4o-mini"

    # Tenant
    PLATFORM_SCHEMA: str = "platform"
    TENANT_SCHEMA_PREFIX: str = "tenant_"

    # Secret encryption
    MASTER_KEK: str | None = None

    # GitHub OAuth
    GITHUB_CLIENT_ID: str | None = None
    GITHUB_CLIENT_SECRET: str | None = None
    GITHUB_OAUTH_REDIRECT_URL: str = "http://localhost:3000/integrations/github/callback"
    GITHUB_WEBHOOK_SECRET: str = "change-me-webhook-secret"

    # Public app URL (used in OAuth state and webhook URLs)
    APP_PUBLIC_URL: str = "http://localhost:8000"
    WEB_PUBLIC_URL: str = "http://localhost:3000"

    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = 240
    RATE_LIMIT_BURST: int = 60
    RATE_LIMIT_BURST_WINDOW: float = 5.0

    # Backup / DR
    BACKUP_BUCKET_PREFIX: str = "backups-"

    # Observability backends (per-tenant clients fall back to demo mode if unset)
    PROMETHEUS_URL: str | None = None
    LOKI_URL: str | None = None
    ALERTMANAGER_URL: str | None = None
    SLACK_WEBHOOK_URL: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
