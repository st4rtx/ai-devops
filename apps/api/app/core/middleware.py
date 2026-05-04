"""Middleware that resolves tenant context from JWT."""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.security import decode_token

PUBLIC_PATHS = {
    "/",
    "/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/refresh",
}


class TenantMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request.state.tenant_id = None
        request.state.user_id = None
        request.state.roles = []

        if (
            request.url.path in PUBLIC_PATHS
            or request.url.path.startswith("/api/v1/auth/")
            or request.url.path.startswith("/api/v1/webhooks/")
            or request.url.path.startswith("/api/v1/sso/")
        ):
            return await call_next(request)

        auth = request.headers.get("authorization", "")
        if auth.startswith("Bearer "):
            token = auth.removeprefix("Bearer ").strip()
            try:
                payload = decode_token(token)
                request.state.user_id = payload.get("sub")
                request.state.tenant_id = payload.get("tid")
                request.state.roles = payload.get("roles", [])
            except ValueError:
                pass

        return await call_next(request)
