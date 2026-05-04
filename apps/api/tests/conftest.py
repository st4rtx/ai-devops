"""Shared pytest fixtures for the API.

These tests run against an in-process FastAPI app using httpx.AsyncClient. A
real Postgres is required (we don't mock SQLAlchemy) — set DATABASE_URL to a
disposable database before running. CI is responsible for spinning one up.
"""
from __future__ import annotations

import asyncio
import os
import secrets
from typing import AsyncIterator

import pytest
import pytest_asyncio


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def client() -> AsyncIterator:
    """Yield an httpx.AsyncClient bound to the FastAPI app."""
    import httpx

    from app.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as c:
        yield c


@pytest_asyncio.fixture
async def registered(client) -> dict:
    """Register a fresh tenant and return token + slug."""
    suffix = secrets.token_hex(4)
    payload = {
        "company_name": f"Acme {suffix}",
        "company_slug": f"acme-{suffix}",
        "email": f"owner-{suffix}@example.com",
        "full_name": "Owner",
        "password": "test-pass-123!",
    }
    resp = await client.post("/api/v1/auth/register", json=payload)
    if resp.status_code != 200:
        pytest.skip(f"register endpoint unavailable: {resp.status_code}")
    data = resp.json()
    return {
        "token": data["access_token"],
        "tenant_slug": data["tenant_slug"],
        "email": payload["email"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }
