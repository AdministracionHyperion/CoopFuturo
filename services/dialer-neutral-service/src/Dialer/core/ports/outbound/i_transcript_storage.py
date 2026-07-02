"""Interface for transcript storage (GCS)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ITranscriptStorage(ABC):
    @abstractmethod
    async def upload_transcript(
        self,
        conversation_id: str,
        transcript: dict[str, Any] | list[Any],
    ) -> str:
        """Upload transcript and return the storage URL."""
        ...
