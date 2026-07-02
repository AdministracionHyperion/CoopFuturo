"""Interface for audio storage (GCS)."""

from __future__ import annotations

from abc import ABC, abstractmethod


class IAudioStorage(ABC):
    @abstractmethod
    async def upload_audio(
        self,
        conversation_id: str,
        audio_data: bytes,
        content_type: str = "audio/mpeg",
    ) -> str:
        """Upload audio and return the storage URL."""
        ...

    @abstractmethod
    async def upload_from_url(
        self,
        conversation_id: str,
        audio_url: str,
    ) -> str:
        """Download audio from URL and upload to storage. Return storage URL."""
        ...
