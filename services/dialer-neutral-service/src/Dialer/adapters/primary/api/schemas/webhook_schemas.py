"""Pydantic schemas — webhooks, campaigns, stats.

Each schema carries ``json_schema_extra={"example": ...}`` so the Swagger UI
at ``/docs`` renders real payloads for every endpoint. Descriptions are in
English to stay consistent with OpenAPI best practices.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


# -------------------------------------------------------------------------
# Webhook payloads — from ElevenLabs post-call
# -------------------------------------------------------------------------


class WebhookPayload(BaseModel):
    """Post-call webhook payload delivered by ElevenLabs Conversational AI.

    The Dialer accepts this payload, uploads the audio/transcript to GCS,
    classifies the first 3s via the AMD microservice, and persists the
    final call outcome.
    """

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "conversation_id": "conv_abc123",
            "agent_id": "agent_xyz789",
            "status": "completed",
            "transcript": [
                {"role": "agent", "text": "Hola, buenos dias"},
                {"role": "user", "text": "Hola, aqui"},
            ],
            "audio_url": "https://example.invalid/audio/REDACTED",
            "summary": "Agent introduced product; user agreed to receive info.",
            "metadata": {
                "duration_sec": 42.5,
                "disconnection_reason": "agent_hangup",
            },
        }
    })

    conversation_id: str = Field(..., description="ElevenLabs conversation UUID.")
    agent_id: Optional[str] = Field(None, description="Agent that handled the call.")
    status: Optional[str] = Field(
        None,
        description=(
            "ElevenLabs-reported status. The Dialer overrides it with its own "
            "CallStatus derived from AMD."
        ),
    )
    transcript: Optional[list[Any]] = Field(
        None, description="Ordered list of transcript turns (role + text)."
    )
    audio_url: Optional[str] = Field(
        None, description="HTTPS URL to the full call recording (MP3/WAV)."
    )
    summary: Optional[str] = Field(
        None, description="LLM-generated one-paragraph summary of the call."
    )
    metadata: Optional[dict[str, Any]] = Field(
        None, description="Opaque metadata bag: duration_sec, disconnection_reason, etc."
    )


class WebhookAcceptedResponse(BaseModel):
    """Acknowledgement returned by the webhook endpoint."""

    model_config = ConfigDict(json_schema_extra={
        "example": {"status": "accepted", "conversation_id": "conv_abc123"}
    })

    status: str
    conversation_id: str


# -------------------------------------------------------------------------
# Campaign schemas
# -------------------------------------------------------------------------


class CampaignCreateRequest(BaseModel):
    """Body for ``POST /api/campaigns/`` — creates a new campaign in DRAFT."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "name": "Outbound April 2026",
            "agent_id": "agent_xyz789",
            "target_calls": 100000,
        }
    })

    name: str = Field(..., min_length=1, max_length=200, description="Human-friendly campaign name.")
    agent_id: str = Field(
        ..., description="ElevenLabs agent_id that will handle the calls."
    )
    target_calls: int = Field(
        0,
        ge=0,
        description=(
            "Target number of calls to launch. ``0`` means launch every contact "
            "loaded into the campaign."
        ),
    )


class CampaignResponse(BaseModel):
    """Campaign state + live counters."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "id": "c_5f2e1a",
            "name": "Outbound April 2026",
            "agent_id": "agent_xyz789",
            "status": "active",
            "target_calls": 100000,
            "calls_launched": 42531,
            "calls_answered": 15022,
            "calls_failed": 102,
            "contact_rate": 0.353,
        }
    })

    id: str
    name: str
    agent_id: str
    status: str = Field(
        ..., description="One of: draft, active, paused, completed, cancelled."
    )
    target_calls: int
    calls_launched: int
    calls_answered: int
    calls_failed: int
    contact_rate: float = Field(
        ..., ge=0.0, le=1.0, description="calls_answered / calls_launched (0-1)."
    )


# -------------------------------------------------------------------------
# Contact upload (multipart/form-data) — POST /api/campaigns/{id}/contacts
# -------------------------------------------------------------------------


class ContactUploadResponse(BaseModel):
    """Result of ingesting a CSV/XLSX of contacts into a campaign.

    ``contacts_loaded`` is the number of rows **persisted** — it excludes
    rows with malformed or missing phone numbers. ``contacts_invalid`` is
    the delta between rows read and rows persisted, so the caller can
    surface a warning to the user.
    """

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "campaign_id": "c_5f2e1a",
            "file_name": "april_leads.csv",
            "rows_read": 12450,
            "contacts_loaded": 12301,
            "contacts_invalid": 149,
            "total_contacts_in_campaign": 12301,
        }
    })

    campaign_id: str
    file_name: str
    rows_read: int = Field(..., ge=0, description="Rows parsed from the file (including invalid).")
    contacts_loaded: int = Field(..., ge=0, description="Rows persisted to the ``contacts`` table.")
    contacts_invalid: int = Field(..., ge=0, description="Rows skipped due to bad phone / missing columns.")
    total_contacts_in_campaign: int = Field(
        ...,
        ge=0,
        description=(
            "Running total of contacts in this campaign after the upload. "
            "Equals ``contacts_loaded`` for a fresh campaign, higher when "
            "the user appends to an existing list."
        ),
    )


# -------------------------------------------------------------------------
# Runtime stats (live dispatcher)
# -------------------------------------------------------------------------


class StatsResponse(BaseModel):
    """Live dispatcher counters — refreshed in-memory each dispatch cycle."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "launched": 42531,
            "answered": 15022,
            "failed": 102,
            "contact_rate": 0.353,
            "current_cps": 38,
            "active_workers": 120,
        }
    })

    launched: int
    answered: int
    failed: int
    contact_rate: float
    current_cps: int = Field(..., description="Calls-per-second the dispatcher is currently running at.")
    active_workers: int = Field(..., description="Async tasks currently awaiting ElevenLabs acks.")


class HealthResponse(BaseModel):
    """Deep health check including backing services."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "status": "ok",
            "database": "up",
            "redis": "up",
            "timestamp": "2026-04-22T20:00:00Z",
        }
    })

    status: str
    database: str
    redis: str
    timestamp: str
