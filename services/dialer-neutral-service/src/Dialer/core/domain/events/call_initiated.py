"""Domain event: a call has been initiated."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class CallInitiated:
    call_id: str
    campaign_id: str
    conversation_id: str
    phone_to: str
    ddi_number_id: str
    agent_id: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
