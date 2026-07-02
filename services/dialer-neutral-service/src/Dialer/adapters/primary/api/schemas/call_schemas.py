"""Pydantic schemas for call endpoints (/api/calls/*).

The ``AMDClassification`` nested object preserves the full AMD output so the
frontend can render heat-maps, confidence bars and rule-triggered badges.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class AMDClassification(BaseModel):
    """Per-call AMD classification snapshot."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "label": 2,
            "label_name": "Voicemail",
            "confidence": 0.94,
            "rule_triggered": "BEEP_DETECTED",
            "was_fallback": False,
            "latency_ms": 48.0,
            "classified_at": "2026-04-22T19:52:15Z",
        }
    })

    label: int = Field(..., ge=0, le=4, description="0=Human 1=Machine 2=Voicemail 3=IVR 4=SilenceTone.")
    label_name: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    rule_triggered: Optional[str] = Field(
        None,
        description=(
            "Name of the hard-rule that fired, if any (e.g. BEEP_DETECTED). "
            "Empty when the decision came from the LightGBM model."
        ),
    )
    was_fallback: bool = Field(
        False,
        description=(
            "True when the AMD backend was unreachable and a safe Human "
            "fallback was used. Downstream consumers should treat the "
            "classification as low-confidence."
        ),
    )
    latency_ms: Optional[float] = None
    classified_at: Optional[datetime] = None


class CallResponse(BaseModel):
    """Single call record — includes AMD enrichment when available."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "id": "call_c0f1a2",
            "campaign_id": "c_5f2e1a",
            "contact_id": 1042,
            "phone_to": "[PHONE_REDACTED]",
            "agent_id": "agent_xyz789",
            "status": "voicemail",
            "ddi_number_id": "pn_f8e9a0",
            "ddi_number": "[PHONE_REDACTED]",
            "conversation_id": "conv_abc123",
            "duration_sec": 12.8,
            "initiated_at": "2026-04-22T19:51:33Z",
            "completed_at": "2026-04-22T19:51:52Z",
            "audio_gcs_url": "gs://next-voice-documents/calls/audio/conv/conv_abc123.mp3",
            "transcript_summary": None,
            "amd": {
                "label": 2,
                "label_name": "Voicemail",
                "confidence": 0.94,
                "rule_triggered": "BEEP_DETECTED",
                "was_fallback": False,
                "latency_ms": 48.0,
                "classified_at": "2026-04-22T19:51:56Z",
            },
        }
    })

    id: str
    campaign_id: str
    contact_id: int
    phone_to: str
    agent_id: str
    status: str
    ddi_number_id: Optional[str] = None
    ddi_number: Optional[str] = None
    conversation_id: Optional[str] = None
    duration_sec: Optional[float] = None
    initiated_at: Optional[datetime] = None
    answered_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    audio_gcs_url: Optional[str] = None
    transcript_gcs_url: Optional[str] = None
    transcript_summary: Optional[str] = None
    amd: Optional[AMDClassification] = None
    outcome_data: Optional[dict[str, Any]] = None
