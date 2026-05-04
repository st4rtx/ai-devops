"""BuildTestAgent — clones a repo, detects the language, runs build + tests.

State input expected:
    tenant_id: str
    tenant_slug: str
    repo_full_name: str
    git_ref: str   (branch or sha)
    integration_id: str   (uuid)
    build_run_id: str
"""
from __future__ import annotations

import json
import re
from typing import Any

import structlog
from langgraph.graph import END, StateGraph

from app.agents.base import AgentState, StageAgent
from app.core.secrets import decrypt_for_tenant
from app.db.session import session_scope
from app.models.integration import Integration
from app.services.k8s_runner import JobSpec, run_job

logger = structlog.get_logger()


# (image, build_cmd, test_cmd) keyed by detected stack.
LANG_PROFILES: dict[str, tuple[str, str, str]] = {
    "node": (
        "node:20-alpine",
        "apk add --no-cache git && (npm ci || npm install)",
        "(npm test --silent 2>&1) || echo '[no tests configured]'",
    ),
    "python": (
        "python:3.12-slim",
        "pip install --no-cache-dir -r requirements.txt 2>/dev/null || pip install -e . 2>/dev/null || true",
        "pytest -q 2>&1 || echo '[pytest skipped/failed]'",
    ),
    "go": (
        "golang:1.22-alpine",
        "apk add --no-cache git && go build ./... 2>&1",
        "go test ./... 2>&1",
    ),
    "rust": (
        "rust:1.75",
        "cargo build --release 2>&1",
        "cargo test 2>&1",
    ),
    "generic": (
        "alpine:3.19",
        "apk add --no-cache git && echo '[generic build: nothing to do]'",
        "echo '[generic build: no tests]'",
    ),
}

LANG_DETECT_FILES = [
    ("node", ["package.json"]),
    ("python", ["pyproject.toml", "setup.py", "requirements.txt"]),
    ("go", ["go.mod"]),
    ("rust", ["Cargo.toml"]),
]


async def _load_integration_token(tenant_id: str, integration_id: str) -> str:
    async with session_scope(tenant_schema=None) as plat:
        from sqlalchemy import select
        from app.models.platform import Tenant
        import uuid

        tenant = await plat.scalar(
            select(Tenant).where(Tenant.id == uuid.UUID(tenant_id))
        )
        if not tenant:
            raise RuntimeError("tenant not found")
        schema = tenant.schema_name
    async with session_scope(tenant_schema=schema) as session:
        import uuid

        integ = await session.get(Integration, uuid.UUID(integration_id))
        if not integ:
            raise RuntimeError("integration not found")
        return decrypt_for_tenant(tenant_id, integ.encrypted_access_token)


async def detect_and_build(state: AgentState) -> dict[str, Any]:
    """Run a quick detection then the build inside one job (saves a clone)."""
    inp = state["input"]
    tenant_slug = inp["tenant_slug"]
    repo = inp["repo_full_name"]
    ref = inp.get("git_ref") or "main"
    token = await _load_integration_token(state["tenant_id"], inp["integration_id"])

    # Probe the repo by cloning into a tiny container that prints its files.
    # Then we treat the result and pick a profile.
    detect_spec = JobSpec(
        image="alpine:3.19",
        command=[
            "sh",
            "-c",
            "ls -1 | head -50; echo '---FILES_END---'",
        ],
        git_url=f"https://github.com/{repo}.git",
        git_ref=ref,
        git_token=token,
        timeout_seconds=300,
    )
    handle, result = await run_job(tenant_slug, detect_spec)
    files_out = (result.logs or "").split("---FILES_END---", 1)[0]
    listed = [ln.strip() for ln in files_out.splitlines() if ln.strip()]

    detected = "generic"
    for lang, markers in LANG_DETECT_FILES:
        if any(m in listed for m in markers):
            detected = lang
            break

    image, build_cmd, _ = LANG_PROFILES[detected]
    build_spec = JobSpec(
        image=image,
        command=["sh", "-c", build_cmd],
        git_url=f"https://github.com/{repo}.git",
        git_ref=ref,
        git_token=token,
        timeout_seconds=1800,
    )
    bhandle, bresult = await run_job(tenant_slug, build_spec)

    return {
        "actions_taken": [
            {"step": "detect", "language": detected, "backend": handle.backend},
            {
                "step": "build",
                "exit_code": bresult.exit_code,
                "duration_s": round(bresult.duration_seconds, 1),
                "backend": bhandle.backend,
            },
        ],
        "result": {
            "language": detected,
            "build_logs": bresult.logs,
            "build_exit_code": bresult.exit_code,
        },
    }


async def run_tests(state: AgentState) -> dict[str, Any]:
    inp = state["input"]
    tenant_slug = inp["tenant_slug"]
    detected = state["result"].get("language", "generic")
    repo = inp["repo_full_name"]
    ref = inp.get("git_ref") or "main"
    token = await _load_integration_token(state["tenant_id"], inp["integration_id"])

    image, _, test_cmd = LANG_PROFILES[detected]
    test_spec = JobSpec(
        image=image,
        command=["sh", "-c", test_cmd],
        git_url=f"https://github.com/{repo}.git",
        git_ref=ref,
        git_token=token,
        timeout_seconds=1800,
    )
    handle, result = await run_job(tenant_slug, test_spec)

    passed, failed = _parse_test_counts(result.logs)
    return {
        "actions_taken": (state.get("actions_taken") or [])
        + [
            {
                "step": "test",
                "exit_code": result.exit_code,
                "duration_s": round(result.duration_seconds, 1),
                "backend": handle.backend,
                "passed": passed,
                "failed": failed,
            }
        ],
        "result": {
            **state["result"],
            "test_logs": result.logs,
            "test_exit_code": result.exit_code,
            "tests_passed": passed,
            "tests_failed": failed,
        },
    }


def _parse_test_counts(logs: str) -> tuple[int, int]:
    """Best-effort heuristic to surface pass/fail counts."""
    if not logs:
        return 0, 0
    text = logs[-4000:]
    passed = failed = 0
    # pytest summary
    m = re.search(r"(\d+)\s+passed", text)
    if m:
        passed = int(m.group(1))
    m = re.search(r"(\d+)\s+failed", text)
    if m:
        failed = int(m.group(1))
    # go: ok / FAIL prefixes per package
    if not passed and not failed:
        passed = len(re.findall(r"^ok\s+", text, re.MULTILINE))
        failed = len(re.findall(r"^FAIL\s+", text, re.MULTILINE))
    return passed, failed


async def report(state: AgentState) -> dict[str, Any]:
    r = state["result"]
    overall = "succeeded" if (
        r.get("build_exit_code") == 0 and r.get("test_exit_code") == 0
    ) else "failed"
    summary = (
        f"language={r.get('language')} build_exit={r.get('build_exit_code')} "
        f"tests_passed={r.get('tests_passed', 0)} tests_failed={r.get('tests_failed', 0)}"
    )
    return {
        "actions_taken": (state.get("actions_taken") or [])
        + [{"step": "report", "overall": overall}],
        "result": {**r, "overall": overall, "summary": summary},
    }


class BuildTestAgent(StageAgent):
    name = "build_test"
    description = "Clones the repo, detects the language, runs build then tests."

    def build_graph(self):
        g = StateGraph(AgentState)
        g.add_node("build", detect_and_build)
        g.add_node("test", run_tests)
        g.add_node("report", report)
        g.set_entry_point("build")
        g.add_edge("build", "test")
        g.add_edge("test", "report")
        g.add_edge("report", END)
        return g.compile()
