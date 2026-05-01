"""Pydantic schemas for agent endpoints."""
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class AgentRunCreate(BaseModel):
    agent_type: str
    input_payload: dict[str, Any] = {}


class AgentRunResponse(BaseModel):
    id: UUID
    agent_type: str
    status: str
    input_payload: dict[str, Any]
    output_payload: dict[str, Any] | None = None
    error: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime

    class Config:
        from_attributes = True
