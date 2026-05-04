"""Outbound alert routing — Slack webhook + GitHub Issue + log sink."""
from __future__ import annotations

from typing import Any

import httpx
import structlog

from app.core.config import settings

logger = structlog.get_logger()


async def send_slack(text: str, blocks: list[dict[str, Any]] | None = None) -> bool:
    if not settings.SLACK_WEBHOOK_URL:
        logger.info("slack_skipped", reason="no_webhook")
        return False
    payload: dict[str, Any] = {"text": text}
    if blocks:
        payload["blocks"] = blocks
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.post(settings.SLACK_WEBHOOK_URL, json=payload)
            return r.status_code < 400
    except Exception as exc:  # noqa: BLE001
        logger.warning("slack_send_failed", error=str(exc))
        return False


async def open_github_issue(
    *,
    repo_full_name: str,
    title: str,
    body: str,
    token: str,
    labels: list[str] | None = None,
) -> str | None:
    url = f"https://api.github.com/repos/{repo_full_name}/issues"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload: dict[str, Any] = {"title": title, "body": body}
    if labels:
        payload["labels"] = labels
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(url, headers=headers, json=payload)
            if r.status_code >= 400:
                logger.warning("gh_issue_failed", status=r.status_code, body=r.text)
                return None
            return r.json().get("html_url")
    except Exception as exc:  # noqa: BLE001
        logger.warning("gh_issue_exception", error=str(exc))
        return None
