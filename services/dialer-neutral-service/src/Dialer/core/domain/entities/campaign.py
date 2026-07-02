"""Campaign aggregate — represents a dialing campaign."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


class CampaignStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass
class Campaign:
    id: str
    name: str
    agent_id: str
    status: CampaignStatus = CampaignStatus.DRAFT
    target_calls: int = 0
    calls_launched: int = 0
    calls_answered: int = 0
    calls_failed: int = 0
    config: dict[str, Any] = field(default_factory=dict)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    @classmethod
    def create(cls, name: str, agent_id: str, target_calls: int = 0, **config: Any) -> Campaign:
        now = datetime.now(timezone.utc)
        return cls(
            id=str(uuid.uuid4()),
            name=name,
            agent_id=agent_id,
            target_calls=target_calls,
            config=config,
            created_at=now,
            updated_at=now,
        )

    def start(self) -> None:
        if self.status not in (CampaignStatus.DRAFT, CampaignStatus.PAUSED):
            raise ValueError(f"Cannot start campaign in {self.status.value} state")
        self.status = CampaignStatus.ACTIVE
        self.started_at = self.started_at or datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def pause(self) -> None:
        if self.status != CampaignStatus.ACTIVE:
            raise ValueError("Can only pause an active campaign")
        self.status = CampaignStatus.PAUSED
        self.updated_at = datetime.now(timezone.utc)

    def complete(self) -> None:
        self.status = CampaignStatus.COMPLETED
        self.completed_at = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def cancel(self) -> None:
        if self.status == CampaignStatus.COMPLETED:
            raise ValueError("Cannot cancel a completed campaign")
        self.status = CampaignStatus.CANCELLED
        self.updated_at = datetime.now(timezone.utc)

    def record_launched(self) -> None:
        self.calls_launched += 1
        self.updated_at = datetime.now(timezone.utc)

    def record_answered(self) -> None:
        self.calls_answered += 1
        self.updated_at = datetime.now(timezone.utc)

    def record_failed(self) -> None:
        self.calls_failed += 1
        self.updated_at = datetime.now(timezone.utc)

    @property
    def contact_rate(self) -> float:
        if self.calls_launched == 0:
            return 0.0
        return self.calls_answered / self.calls_launched

    @property
    def progress(self) -> float:
        if self.target_calls == 0:
            return 0.0
        return min(1.0, self.calls_launched / self.target_calls)

    @property
    def is_complete(self) -> bool:
        return self.target_calls > 0 and self.calls_launched >= self.target_calls

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "agent_id": self.agent_id,
            "status": self.status.value,
            "target_calls": self.target_calls,
            "calls_launched": self.calls_launched,
            "calls_answered": self.calls_answered,
            "calls_failed": self.calls_failed,
            "config": self.config,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }
