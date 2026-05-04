"""In-process pub/sub event bus for SSE.

For multi-replica deployments swap the implementation for Redis pub/sub —
the public API (publish/subscribe) is identical.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any
from uuid import UUID


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)

    def _key(self, tenant_id: UUID | str) -> str:
        return f"tenant:{tenant_id}"

    async def publish(self, tenant_id: UUID | str, event: dict[str, Any]) -> None:
        for q in list(self._subscribers[self._key(tenant_id)]):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def subscribe(self, tenant_id: UUID | str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers[self._key(tenant_id)].add(q)
        return q

    def unsubscribe(self, tenant_id: UUID | str, q: asyncio.Queue) -> None:
        self._subscribers[self._key(tenant_id)].discard(q)


bus = EventBus()
