"""Thin Loki client with synthetic fallback."""
from __future__ import annotations

import random
import time
from dataclasses import dataclass

import httpx
import structlog

from app.core.config import settings

logger = structlog.get_logger()


@dataclass
class LogEntry:
    timestamp: float
    level: str
    message: str
    labels: dict[str, str]


def _scope(query: str, namespace: str | None) -> str:
    if not namespace:
        return query
    inj = f'namespace="{namespace}"'
    if "{" in query:
        return query.replace("{", "{" + inj + ",", 1)
    return f'{{{inj}}} |~ "{query}"' if query else f'{{{inj}}}'


async def search_logs(
    query: str,
    *,
    namespace: str | None = None,
    minutes: int = 30,
    limit: int = 200,
) -> list[LogEntry]:
    end_ns = int(time.time() * 1e9)
    start_ns = end_ns - minutes * 60 * int(1e9)
    if not settings.LOKI_URL:
        return _synthetic_logs(query, namespace, limit)

    url = f"{settings.LOKI_URL.rstrip('/')}/loki/api/v1/query_range"
    params = {
        "query": _scope(query, namespace),
        "start": start_ns,
        "end": end_ns,
        "limit": limit,
        "direction": "backward",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            data = r.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("loki_unavailable", error=str(exc))
        return _synthetic_logs(query, namespace, limit)

    out: list[LogEntry] = []
    for stream in (data.get("data") or {}).get("result", []):
        labels = stream.get("stream", {}) or {}
        for ts, line in stream.get("values", []) or []:
            level = "info"
            lower = line.lower()
            if "error" in lower or "panic" in lower:
                level = "error"
            elif "warn" in lower:
                level = "warn"
            out.append(
                LogEntry(
                    timestamp=int(ts) / 1e9,
                    level=level,
                    message=line,
                    labels=labels,
                )
            )
    return out


def _synthetic_logs(query: str, namespace: str | None, limit: int) -> list[LogEntry]:
    rng = random.Random(hash((query, namespace)) & 0xFFFFFFFF)
    levels = ["info", "info", "info", "warn", "error"]
    samples = [
        "GET /api/v1/health 200 4ms",
        "POST /api/v1/orders 201 23ms",
        "user signed in user_id=42",
        "request retried after 500",
        "DB connection pool saturated",
        "panic: nil pointer dereference at handler.go:128",
        "checkout completed total=42.13 USD",
        "rate limit exceeded for ip=10.2.3.4",
    ]
    now = time.time()
    out: list[LogEntry] = []
    for i in range(min(limit, 80)):
        out.append(
            LogEntry(
                timestamp=now - i * rng.uniform(0.5, 8.0),
                level=rng.choice(levels),
                message=rng.choice(samples),
                labels={"namespace": namespace or "demo", "app": "app"},
            )
        )
    return out
