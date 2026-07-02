"""ElevenLabs Agent entity."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


@dataclass
class Agent:
    agent_id: str
    name: str
    created_at: Optional[datetime] = None
    tags: list[str] = field(default_factory=list)
    phone_numbers: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Agent:
        metadata = data.get("metadata", {})
        created_unix = metadata.get("created_at_unix_secs")
        created = (
            datetime.fromtimestamp(created_unix, tz=timezone.utc)
            if created_unix
            else None
        )
        return cls(
            agent_id=data.get("agent_id", ""),
            name=data.get("name", ""),
            created_at=created,
            tags=data.get("tags", []),
            phone_numbers=data.get("phone_numbers", []),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "created_at": self.created_at,
            "tags": self.tags,
        }
