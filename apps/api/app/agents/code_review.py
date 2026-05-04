"""CodeReviewAgent — analyzes a pull request diff using an LLM and posts a review.

State input expected:
    tenant_id: str
    repo_full_name: str   (e.g. "octocat/hello")
    pr_number: int
    head_sha: str
    pr_title: str
    pr_url: str
    integration_id: str   (uuid of the github Integration row)
"""
from __future__ import annotations

import json
from typing import Any

import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from app.agents.base import AgentState, StageAgent
from app.core.config import settings
from app.core.secrets import decrypt_for_tenant
from app.db.session import session_scope
from app.integrations.github_client import GitHubClient
from app.models.integration import Integration

logger = structlog.get_logger()

SYSTEM_PROMPT = """You are an expert software engineer performing a code review.

Given a pull request title and unified diff, return STRICT JSON with this shape:
{
  "summary": "2-4 sentence overview of the change",
  "score": <integer 0-100, overall quality>,
  "findings": [
    {"severity": "info|low|medium|high|critical",
     "category": "bug|security|performance|style|test|docs",
     "file": "path/to/file",
     "message": "what's wrong and how to fix it"}
  ]
}

Rules:
- Be concrete; reference exact files/lines when possible.
- Prefer fewer, high-signal findings over many trivial ones (max 8).
- Output ONLY the JSON. No markdown fences, no preface.
"""


def _truncate_diff(diff: str, max_chars: int = 60_000) -> str:
    if len(diff) <= max_chars:
        return diff
    return diff[:max_chars] + "\n\n[...diff truncated for length...]"


async def _load_token(tenant_id: str, integration_id: str) -> str:
    async with session_scope(tenant_schema=None) as plat:
        from app.models.platform import Tenant

        from sqlalchemy import select

        tenant = await plat.scalar(
            select(Tenant).where(Tenant.id == __import__("uuid").UUID(tenant_id))
        )
        if not tenant:
            raise RuntimeError("tenant not found")
        schema = tenant.schema_name
    async with session_scope(tenant_schema=schema) as session:
        integ = await session.get(Integration, __import__("uuid").UUID(integration_id))
        if not integ:
            raise RuntimeError("integration not found")
        return decrypt_for_tenant(tenant_id, integ.encrypted_access_token)


async def fetch_pr(state: AgentState) -> dict[str, Any]:
    inp = state["input"]
    token = await _load_token(state["tenant_id"], inp["integration_id"])
    gh = GitHubClient(token)
    pr = await gh.get_pr(inp["repo_full_name"], inp["pr_number"])
    diff = await gh.get_pr_diff(inp["repo_full_name"], inp["pr_number"])
    return {
        "actions_taken": [{"step": "fetch_pr", "files_changed": pr.get("changed_files")}],
        "result": {"pr": {"title": pr["title"], "body": pr.get("body") or ""}, "diff": diff},
    }


async def analyze_with_llm(state: AgentState) -> dict[str, Any]:
    pr = state["result"]["pr"]
    diff = _truncate_diff(state["result"]["diff"])

    # Lazy import so the module can be imported without a key in tests.
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=settings.DEFAULT_LLM_MODEL,
        api_key=settings.OPENAI_API_KEY,
        temperature=0.1,
    )
    user = (
        f"PR title: {pr['title']}\n\n"
        f"PR description:\n{pr['body'][:2000]}\n\n"
        f"Unified diff:\n```diff\n{diff}\n```"
    )
    resp = await llm.ainvoke(
        [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user)]
    )
    text = resp.content if isinstance(resp.content, str) else str(resp.content)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Try to recover by extracting the first {...} block.
        import re

        m = re.search(r"\{.*\}", text, re.DOTALL)
        parsed = json.loads(m.group(0)) if m else {
            "summary": "Could not parse model output.",
            "score": 0,
            "findings": [],
        }

    return {
        "actions_taken": (state.get("actions_taken") or []) + [{"step": "analyze"}],
        "result": {**state["result"], "review": parsed},
    }


def _format_comment(review: dict[str, Any]) -> str:
    lines = [
        "## 🤖 AI Code Review",
        "",
        review.get("summary", "_no summary_"),
        "",
        f"**Score:** {review.get('score', '–')}/100",
        "",
    ]
    findings = review.get("findings", []) or []
    if not findings:
        lines.append("No findings — looks good.")
    else:
        lines.append("### Findings")
        for f in findings:
            sev = (f.get("severity") or "info").upper()
            cat = f.get("category", "general")
            file = f.get("file") or "—"
            msg = f.get("message", "")
            lines.append(f"- **[{sev}/{cat}]** `{file}` — {msg}")
    lines += ["", "_Posted by ai-devops-platform_"]
    return "\n".join(lines)


async def post_comment(state: AgentState) -> dict[str, Any]:
    inp = state["input"]
    review = state["result"]["review"]
    body = _format_comment(review)
    token = await _load_token(state["tenant_id"], inp["integration_id"])
    gh = GitHubClient(token)
    posted = await gh.post_pr_comment(inp["repo_full_name"], inp["pr_number"], body)
    return {
        "actions_taken": (state.get("actions_taken") or []) + [{"step": "post_comment"}],
        "result": {
            "summary": review.get("summary"),
            "score": review.get("score"),
            "findings": review.get("findings", []),
            "comment_url": posted.get("html_url") if posted else None,
        },
    }


class CodeReviewAgent(StageAgent):
    name = "code_review"
    description = "Reviews a pull request and posts findings as a GitHub comment."

    def build_graph(self):
        g = StateGraph(AgentState)
        g.add_node("fetch", fetch_pr)
        g.add_node("analyze", analyze_with_llm)
        g.add_node("post", post_comment)
        g.set_entry_point("fetch")
        g.add_edge("fetch", "analyze")
        g.add_edge("analyze", "post")
        g.add_edge("post", END)
        return g.compile()
