"""Thin GitHub REST client used by agents.

We deliberately keep this minimal — only the calls CodeReviewAgent needs.
Tokens are decrypted per request from the tenant Integration row.
"""
from __future__ import annotations

from typing import Any

import httpx

GITHUB_API = "https://api.github.com"
USER_AGENT = "ai-devops-platform/0.1"


class GitHubError(Exception):
    pass


class GitHubClient:
    def __init__(self, token: str):
        self._token = token

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": USER_AGENT,
        }

    async def _request(self, method: str, path: str, **kwargs) -> Any:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.request(
                method, f"{GITHUB_API}{path}", headers=self._headers(), **kwargs
            )
            if r.status_code >= 400:
                raise GitHubError(f"{method} {path} -> {r.status_code}: {r.text[:300]}")
            if r.status_code == 204 or not r.content:
                return None
            return r.json()

    async def get_user(self) -> dict[str, Any]:
        return await self._request("GET", "/user")

    async def list_repos(self, per_page: int = 50) -> list[dict[str, Any]]:
        return await self._request(
            "GET",
            "/user/repos",
            params={"per_page": per_page, "sort": "updated", "affiliation": "owner,collaborator"},
        )

    async def get_pr(self, full_name: str, number: int) -> dict[str, Any]:
        return await self._request("GET", f"/repos/{full_name}/pulls/{number}")

    async def get_pr_diff(self, full_name: str, number: int) -> str:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.get(
                f"{GITHUB_API}/repos/{full_name}/pulls/{number}",
                headers={**self._headers(), "Accept": "application/vnd.github.v3.diff"},
            )
            if r.status_code >= 400:
                raise GitHubError(f"diff {full_name}#{number} -> {r.status_code}")
            return r.text

    async def post_pr_comment(
        self, full_name: str, number: int, body: str
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/repos/{full_name}/issues/{number}/comments",
            json={"body": body},
        )

    async def create_repo_webhook(
        self, full_name: str, callback_url: str, secret: str
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/repos/{full_name}/hooks",
            json={
                "name": "web",
                "active": True,
                "events": ["pull_request"],
                "config": {
                    "url": callback_url,
                    "content_type": "json",
                    "secret": secret,
                    "insecure_ssl": "0",
                },
            },
        )
