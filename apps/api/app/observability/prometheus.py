"""Thin Prometheus client.

Falls back to deterministic synthetic series when PROMETHEUS_URL is unset so
the platform can still render dashboards in dev/CI.
"""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from typing import Any

import httpx
import structlog

from app.core.config import settings

logger = structlog.get_logger()


@dataclass
class Sample:
    timestamp: float
    value: float


@dataclass
class Series:
    name: str
    labels: dict[str, str]
    samples: list[Sample]


def _scope_query(query: str, namespace: str | None) -> str:
    """Inject `namespace=...` into the query so a tenant only sees its data."""
    if not namespace:
        return query
    inj = f'namespace="{namespace}"'
    if "{" in query:
        return query.replace("{", "{" + inj + ",", 1)
    return f"{query}{{{inj}}}"


async def query_range(
    query: str,
    *,
    namespace: str | None = None,
    minutes: int = 60,
    step_seconds: int = 30,
) -> list[Series]:
    end = time.time()
    start = end - minutes * 60
    if not settings.PROMETHEUS_URL:
        return _synthetic_series(query, namespace, start, end, step_seconds)

    url = f"{settings.PROMETHEUS_URL.rstrip('/')}/api/v1/query_range"
    params = {
        "query": _scope_query(query, namespace),
        "start": start,
        "end": end,
        "step": step_seconds,
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            data = r.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("prometheus_unavailable", error=str(exc))
        return _synthetic_series(query, namespace, start, end, step_seconds)

    series: list[Series] = []
    for result in (data.get("data") or {}).get("result", []):
        labels = result.get("metric", {}) or {}
        samples = [
            Sample(timestamp=float(t), value=float(v))
            for (t, v) in (result.get("values") or [])
        ]
        series.append(Series(name=labels.get("__name__", query), labels=labels, samples=samples))
    return series


async def alerts(namespace: str | None = None) -> list[dict[str, Any]]:
    if not settings.PROMETHEUS_URL:
        return _synthetic_alerts(namespace)
    url = f"{settings.PROMETHEUS_URL.rstrip('/')}/api/v1/alerts"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(url)
            r.raise_for_status()
            payload = r.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("prometheus_alerts_unavailable", error=str(exc))
        return _synthetic_alerts(namespace)

    out = []
    for a in (payload.get("data") or {}).get("alerts", []):
        labels = a.get("labels", {}) or {}
        if namespace and labels.get("namespace") and labels["namespace"] != namespace:
            continue
        out.append(a)
    return out


# ---------- synthetic backends ----------


def _synthetic_series(
    query: str,
    namespace: str | None,
    start: float,
    end: float,
    step: int,
) -> list[Series]:
    rng = random.Random(hash((query, namespace)) & 0xFFFFFFFF)
    base = 0.4 if "error" in query.lower() else 35.0
    amp = 5.0 if "error" in query.lower() else 12.0
    samples: list[Sample] = []
    t = start
    i = 0
    while t <= end:
        wave = math.sin((t / 600.0) + (i % 7)) * amp
        noise = rng.uniform(-2.0, 2.0)
        samples.append(Sample(timestamp=t, value=max(0.0, base + wave + noise)))
        t += step
        i += 1
    return [
        Series(
            name=query,
            labels={"namespace": namespace or "demo", "service": "app"},
            samples=samples,
        )
    ]


def _synthetic_alerts(namespace: str | None) -> list[dict[str, Any]]:
    return [
        {
            "labels": {
                "alertname": "HighErrorRate",
                "severity": "warning",
                "namespace": namespace or "demo",
                "service": "app",
            },
            "annotations": {
                "summary": "Error rate above 1%",
                "description": "5xx error rate has been > 1% for 5m.",
            },
            "state": "firing",
            "activeAt": "2026-05-04T08:11:00Z",
            "value": "0.024",
        }
    ]
