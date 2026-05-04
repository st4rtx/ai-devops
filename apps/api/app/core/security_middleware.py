"""Security headers, simple rate limiter, and audit middleware.

The rate limiter is in-process per worker. For production, move to Redis.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Deque

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.services.audit import derive_action, record as audit_record

logger = structlog.get_logger()


# ---- Security headers ----


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=63072000; includeSubDomains; preload",
        )
        response.headers.setdefault("X-XSS-Protection", "0")
        response.headers.setdefault(
            "Permissions-Policy",
            "geolocation=(), camera=(), microphone=()",
        )
        return response


# ---- Rate limiter ----


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window rate limiter keyed by user id, falling back to IP."""

    def __init__(
        self,
        app,
        *,
        per_minute: int = 240,
        burst: int = 60,
        burst_window_seconds: float = 5.0,
    ) -> None:
        super().__init__(app)
        self.per_minute = per_minute
        self.burst = burst
        self.burst_window = burst_window_seconds
        self._minute: dict[str, Deque[float]] = defaultdict(deque)
        self._burst: dict[str, Deque[float]] = defaultdict(deque)

    def _key(self, request: Request) -> str:
        uid = getattr(request.state, "user_id", None)
        if uid:
            return f"u:{uid}"
        client = request.client.host if request.client else "anon"
        return f"ip:{client}"

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip health and docs
        if request.url.path in {"/health", "/docs", "/redoc", "/openapi.json"}:
            return await call_next(request)

        key = self._key(request)
        now = time.monotonic()

        m = self._minute[key]
        while m and now - m[0] > 60.0:
            m.popleft()
        b = self._burst[key]
        while b and now - b[0] > self.burst_window:
            b.popleft()

        if len(m) >= self.per_minute or len(b) >= self.burst:
            retry_after = max(
                int(60.0 - (now - m[0])) if m else 1,
                int(self.burst_window - (now - b[0])) if b else 1,
            )
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded"},
                headers={"Retry-After": str(retry_after)},
            )

        m.append(now)
        b.append(now)
        return await call_next(request)


# ---- Audit middleware ----


# Methods that mutate state — only these are audited.
AUDITED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

# Paths we never audit (noisy or sensitive payloads).
AUDIT_SKIP_PATH_PREFIXES = (
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/refresh",
    "/api/v1/webhooks/",
    "/api/v1/events/",
)


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        if request.method not in AUDITED_METHODS:
            return response
        if any(
            request.url.path.startswith(p) for p in AUDIT_SKIP_PATH_PREFIXES
        ):
            return response
        if response.status_code >= 400:
            return response

        tenant_id = getattr(request.state, "tenant_id", None)
        user_id = getattr(request.state, "user_id", None)
        schema = getattr(request.state, "tenant_schema", None)
        if not tenant_id:
            return response

        # Lazy import to avoid circulars.
        from uuid import UUID

        from app.db.session import session_scope
        from app.models.platform import Tenant
        from sqlalchemy import select

        try:
            if not schema:
                async with session_scope(tenant_schema=None) as plat:
                    t = await plat.scalar(
                        select(Tenant).where(Tenant.id == UUID(tenant_id))
                    )
                    if not t:
                        return response
                    schema = t.schema_name

            await audit_record(
                tenant_schema=schema,
                actor_id=UUID(user_id) if user_id else None,
                action=derive_action(request.method, request.url.path),
                resource_type=request.url.path.strip("/").split("/")[2]
                if len(request.url.path.strip("/").split("/")) > 2
                else "unknown",
                resource_id=None,
                payload={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "ip": request.client.host if request.client else None,
                    "ua": request.headers.get("user-agent", "")[:200],
                },
            )
        except Exception as exc:  # pragma: no cover
            logger.warning("audit_middleware_failed", error=str(exc))

        return response
