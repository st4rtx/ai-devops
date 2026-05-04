"""GitHub OAuth helpers."""
from __future__ import annotations

import secrets
from urllib.parse import urlencode

import httpx

from app.core.config import settings


def build_authorize_url(state: str) -> str:
    if not settings.GITHUB_CLIENT_ID:
        raise RuntimeError("GITHUB_CLIENT_ID is not configured")
    params = {
        "client_id": settings.GITHUB_CLIENT_ID,
        "redirect_uri": settings.GITHUB_OAUTH_REDIRECT_URL,
        "scope": "repo read:user user:email",
        "state": state,
        "allow_signup": "true",
    }
    return f"https://github.com/login/oauth/authorize?{urlencode(params)}"


def new_state() -> str:
    return secrets.token_urlsafe(32)


async def exchange_code(code: str) -> dict:
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(
            "https://github.com/login/oauth/access_token",
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.GITHUB_OAUTH_REDIRECT_URL,
            },
            headers={"Accept": "application/json"},
        )
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise RuntimeError(f"GitHub OAuth error: {data}")
        return data
