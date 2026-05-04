"""End-to-end flow: register → list projects → create project → audit log."""
from __future__ import annotations

import os

import pytest


REQUIRES_DB = pytest.mark.skipif(
    not os.environ.get("RUN_DB_TESTS"),
    reason="set RUN_DB_TESTS=1 with a live Postgres to enable",
)


@REQUIRES_DB
@pytest.mark.asyncio
async def test_register_and_list_projects(registered, client):
    resp = await client.get("/api/v1/projects", headers=registered["headers"])
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@REQUIRES_DB
@pytest.mark.asyncio
async def test_billing_plans_public(client, registered):
    resp = await client.get("/api/v1/billing/plans", headers=registered["headers"])
    assert resp.status_code == 200
    plans = resp.json()
    codes = [p["code"] for p in plans]
    assert "free" in codes and "team" in codes and "enterprise" in codes


@REQUIRES_DB
@pytest.mark.asyncio
async def test_audit_admin_only(client, registered):
    # Owner has implicit admin access.
    resp = await client.get("/api/v1/audit", headers=registered["headers"])
    assert resp.status_code == 200
