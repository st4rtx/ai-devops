"""FastAPI application entry point."""
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.middleware import TenantMiddleware
from app.core.security_middleware import (
    AuditMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
)

configure_logging()
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("starting_app", env=settings.ENV)
    yield
    logger.info("stopping_app")


app = FastAPI(
    title="AI-DevOps API",
    version="0.1.0",
    description="Multi-tenant AI-driven DevOps platform",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Order matters — outermost first.
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    RateLimitMiddleware,
    per_minute=settings.RATE_LIMIT_PER_MINUTE,
    burst=settings.RATE_LIMIT_BURST,
    burst_window_seconds=settings.RATE_LIMIT_BURST_WINDOW,
)
app.add_middleware(AuditMiddleware)
app.add_middleware(TenantMiddleware)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "ai-devops-api"}
