"""DDI / Phone number entity — represents a registered number in ElevenLabs."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


@dataclass
class DDI:
    phone_number_id: str
    phone_number: str = ""
    elevenlabs_id: Optional[str] = None
    label: Optional[str] = None
    provider: str = "telyaco"
    agent_id: Optional[str] = None
    status: str = "active"
    calls_today: int = 0
    calls_total: int = 0
    last_used_at: Optional[datetime] = None
    registered_at: Optional[datetime] = None
    sip_config: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    id: Optional[str] = None

    def __post_init__(self) -> None:
        if self.id is None:
            self.id = str(uuid.uuid4())
        if self.elevenlabs_id is None:
            self.elevenlabs_id = self.phone_number_id
        if self.registered_at is None:
            self.registered_at = datetime.now(timezone.utc)

    def record_usage(self) -> None:
        self.calls_today += 1
        self.calls_total += 1
        self.last_used_at = datetime.now(timezone.utc)

    def reset_daily_counter(self) -> None:
        self.calls_today = 0

    def deactivate(self) -> None:
        self.status = "inactive"

    def activate(self) -> None:
        self.status = "active"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "elevenlabs_id": self.elevenlabs_id,
            "phone_number_id": self.phone_number_id,
            "phone_number": self.phone_number,
            "label": self.label,
            "provider": self.provider,
            "agent_id": self.agent_id,
            "status": self.status,
            "calls_today": self.calls_today,
            "calls_total": self.calls_total,
            "last_used_at": self.last_used_at,
            "registered_at": self.registered_at,
            "sip_config": self.sip_config,
        }
