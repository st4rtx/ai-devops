"""Async SQLAlchemy session factories with per-tenant search_path."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_pre_ping=True,
    echo=settings.DEBUG,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@asynccontextmanager
async def session_scope(tenant_schema: str | None = None) -> AsyncIterator[AsyncSession]:
    """Yield an async session with optional tenant search_path."""
    async with AsyncSessionLocal() as session:
        if tenant_schema:
            # Quote-safe schema name (validated upstream).
            await session.execute(
                text(f'SET search_path TO "{tenant_schema}", "{settings.PLATFORM_SCHEMA}"')
            )
        else:
            await session.execute(
                text(f'SET search_path TO "{settings.PLATFORM_SCHEMA}"')
            )
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
