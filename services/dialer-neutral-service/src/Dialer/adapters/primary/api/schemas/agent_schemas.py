"""Pydantic schemas for agent endpoints (/api/agents/*)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class AgentResponse(BaseModel):
    """ElevenLabs agent summary."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "agent_id": "agent_xyz789",
            "name": "Sales Bot — Colombia",
            "created_at": "2026-03-12T14:21:00Z",
            "tags": ["sales", "es-CO"],
            "phone_count": 12,
        }
    })

    agent_id: str = Field(..., description="ElevenLabs agent identifier.")
    name: str = Field(..., description="Human-friendly agent name.")
    created_at: Optional[datetime] = None
    tags: list[str] = Field(default_factory=list)
    phone_count: int = Field(
        0, description="Number of phone_numbers (DDIs) currently bound to the agent."
    )
