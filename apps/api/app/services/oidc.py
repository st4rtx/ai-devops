"""Minimal generic OIDC client (Authorization Code flow).

Each tenant configures its own OIDC provider (Okta, Auth0, Azure AD, Google
Workspace, ...). We deliberately don't depend on a heavy library — only the
endpoints we use: discovery, token exchange, userinfo.
"""
from __future__ import annotations

import json
import secrets
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class OIDCConfig:
    issuer: str
    client_id: str
    client_secret: str
    redirect_uri: str
    scopes: tuple[str, ...] = ("openid", "email", "profile")


@dataclass(frozen=True)
class OIDCEndpoints:
    authorization_endpoint: str
    token_endpoint: str
    userinfo_endpoint: str | None
    jwks_uri: str | None


async def discover(issuer: str) -> OIDCEndpoints:
    url = issuer.rstrip("/") + "/.well-known/openid-configuration"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()
    return OIDCEndpoints(
        authorization_endpoint=data["authorization_endpoint"],
        token_endpoint=data["token_endpoint"],
        userinfo_endpoint=data.get("userinfo_endpoint"),
        jwks_uri=data.get("jwks_uri"),
    )


def make_state(tenant_slug: str) -> str:
    nonce = secrets.token_urlsafe(16)
    return f"{tenant_slug}:{nonce}"


def parse_state(state: str) -> tuple[str, str]:
    if ":" not in state:
        raise ValueError("Invalid state")
    slug, nonce = state.split(":", 1)
    if not slug or not nonce:
        raise ValueError("Invalid state")
    return slug, nonce


def build_authorize_url(
    endpoints: OIDCEndpoints, cfg: OIDCConfig, state: str
) -> str:
    from urllib.parse import urlencode

    params = {
        "response_type": "code",
        "client_id": cfg.client_id,
        "redirect_uri": cfg.redirect_uri,
        "scope": " ".join(cfg.scopes),
        "state": state,
    }
    return f"{endpoints.authorization_endpoint}?{urlencode(params)}"


async def exchange_code(
    endpoints: OIDCEndpoints, cfg: OIDCConfig, code: str
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            endpoints.token_endpoint,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": cfg.redirect_uri,
                "client_id": cfg.client_id,
                "client_secret": cfg.client_secret,
            },
            headers={"Accept": "application/json"},
        )
        resp.raise_for_status()
        return resp.json()


async def fetch_userinfo(endpoints: OIDCEndpoints, access_token: str) -> dict[str, Any]:
    if not endpoints.userinfo_endpoint:
        return {}
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            endpoints.userinfo_endpoint,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        return resp.json()


def decode_id_token_payload(id_token: str) -> dict[str, Any]:
    """Best-effort decode of the JWT payload without signature check.

    For full security, verify against jwks_uri. Production should integrate
    `python-jose` or `authlib` here.
    """
    import base64

    parts = id_token.split(".")
    if len(parts) < 2:
        return {}
    payload = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(payload).decode("utf-8"))
    except Exception:
        return {}
