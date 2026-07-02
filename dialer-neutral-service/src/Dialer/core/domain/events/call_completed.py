"""Domain event: a call has completed."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass(frozen=True)
class CallCompleted:
    call_id: str
    campaign_id: str
    conversation_id: str
    status: str
    duration_sec: float
    audio_gcs_url: Optional[str] = None
    transcript_gcs_url: Optional[str] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
