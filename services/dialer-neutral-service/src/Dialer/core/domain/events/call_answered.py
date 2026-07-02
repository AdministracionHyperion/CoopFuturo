"""Domain event: a call has been answered."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class CallAnswered:
    call_id: str
    campaign_id: str
    conversation_id: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
