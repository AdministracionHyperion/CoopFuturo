"""Interface for call persistence."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from core.domain.entities.call import Call


class ICallRepository(ABC):
    @abstractmethod
    async def save(self, call: Call) -> None:
        ...

    @abstractmethod
    async def update(self, call: Call) -> None:
        ...

    @abstractmethod
    async def get_by_conversation_id(self, conversation_id: str) -> Optional[Call]:
        ...

    @abstractmethod
    async def buffer_call(self, call: Call) -> None:
        ...

    @abstractmethod
    async def flush(self) -> None:
        ...

    @abstractmethod
    async def mark_completed(
        self,
        conversation_id: str,
        status: str,
        duration_sec: float,
        audio_gcs_url: Optional[str] = None,
        transcript_gcs_url: Optional[str] = None,
        summary: Optional[str] = None,
        outcome_data: Optional[dict[str, Any]] = None,
    ) -> None:
        ...

    @abstractmethod
    async def mark_compliance_skip(self, contact: Any) -> None:
        ...

    @abstractmethod
    async def get_outcomes_last_24h(self) -> Any:
        ...

    @abstractmethod
    async def start_flush_loop(self) -> None:
        ...
