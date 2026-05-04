"""Server-Sent Events for tenant-scoped real-time updates."""
from __future__ import annotations

import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sse_starlette.sse import EventSourceResponse

from app.api.v1.deps import get_current_tenant_id
from app.realtime.event_bus import bus

router = APIRouter()


@router.get("/stream")
async def stream(request: Request, tenant_id: UUID = Depends(get_current_tenant_id)):
    queue = bus.subscribe(tenant_id)

    async def gen():
        try:
            # Heartbeat every 15s so proxies don't kill the connection.
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield {"event": event.get("type", "message"), "data": json.dumps(event)}
                except asyncio.TimeoutError:
                    yield {"event": "ping", "data": "{}"}
        finally:
            bus.unsubscribe(tenant_id, queue)

    return EventSourceResponse(gen())
