"""Smoke tests that don't require a database."""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_security_headers(client):
    resp = await client.get("/health")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert "Strict-Transport-Security" in resp.headers


@pytest.mark.asyncio
async def test_unauthorized_protected_route(client):
    resp = await client.get("/api/v1/projects")
    # Either 401 (auth required) or 400 (no tenant) — never 200.
    assert resp.status_code in (400, 401, 403)
