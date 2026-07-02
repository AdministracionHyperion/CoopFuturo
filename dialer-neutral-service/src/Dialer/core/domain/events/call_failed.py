"""Domain event: a call has failed."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class CallFailed:
    call_id: str
    campaign_id: str
    error_msg: str
    phone_to: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
