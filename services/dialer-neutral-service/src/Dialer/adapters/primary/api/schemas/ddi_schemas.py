"""Pydantic schemas for DDI (phone number) endpoints (/api/ddis/*)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class DDIResponse(BaseModel):
    """Phone number registered in ElevenLabs + our enrichment counters."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "phone_number_id": "pn_f8e9a0",
            "phone_number": "[PHONE_REDACTED]",
            "label": "VoIPCentral-Bogota-001",
            "provider": "sip_trunk",
            "agent_id": "agent_xyz789",
            "status": "active",
            "calls_today": 342,
            "calls_total": 8241,
            "last_used_at": "2026-04-22T19:52:12Z",
        }
    })

    phone_number_id: str
    phone_number: str
    label: Optional[str] = None
    provider: str
    agent_id: Optional[str] = None
    status: str
    calls_today: int = 0
    calls_total: int = 0
    last_used_at: Optional[datetime] = None


class DDIImportRequest(BaseModel):
    """Body for ``POST /api/ddis/`` — imports a SIP trunk number into ElevenLabs.

    If ``outbound_trunk_config`` is omitted, the server uses the VoIPCentral
    credentials from environment variables (``SIP_USERNAME``, ``SIP_PASSWORD``,
    ``SIP_DOMAIN``, ``SIP_TRANSPORT``).
    """

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "phone_number": "[PHONE_REDACTED]",
            "label": "VoIPCentral-Bogota-001",
            "agent_id": "agent_xyz789",
        }
    })

    phone_number: str = Field(
        ..., pattern=r"^\+[1-9]\d{6,14}$",
        description="E.164 phone number (e.g. [PHONE_REDACTED]).",
    )
    label: str = Field(..., min_length=1, max_length=100)
    agent_id: Optional[str] = Field(
        None, description="Optional — bind the number to this agent on import."
    )
    outbound_trunk_config: Optional[dict[str, Any]] = Field(
        None,
        description=(
            "Override the default VoIPCentral trunk config. If null, the server "
            "builds the trunk config from SIP_* env variables."
        ),
    )
    inbound_trunk_config: Optional[dict[str, Any]] = None
