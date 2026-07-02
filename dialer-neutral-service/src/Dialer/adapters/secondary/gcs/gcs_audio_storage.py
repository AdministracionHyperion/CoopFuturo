"""GCS storage for call audio recordings.

Uploads audio in background without blocking the dispatcher.
Max 50 concurrent uploads via semaphore.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import aiohttp
from google.cloud import storage
from google.oauth2 import service_account

from core.ports.outbound.i_audio_storage import IAudioStorage

logger = logging.getLogger(__name__)


class GCSAudioStorage(IAudioStorage):
    MAX_CONCURRENT = asyncio.Semaphore(50)

    def __init__(self, credentials_dict: dict, bucket_name: str, project_id: str):
        creds = service_account.Credentials.from_service_account_info(
            credentials_dict,
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        self._client = storage.Client(credentials=creds, project=project_id)
        self._bucket = self._client.bucket(bucket_name)
        self._bucket_name = bucket_name

    async def upload_audio(
        self,
        conversation_id: str,
        audio_data: bytes,
        content_type: str = "audio/mpeg",
    ) -> str:
        async with self.MAX_CONCURRENT:
            path = f"calls/audio/{conversation_id[:4]}/{conversation_id}.mp3"
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None, self._do_upload, path, audio_data, content_type
            )
            return f"gs://{self._bucket_name}/{path}"

    async def upload_from_url(
        self,
        conversation_id: str,
        audio_url: str,
    ) -> str:
        async with self.MAX_CONCURRENT:
            async with aiohttp.ClientSession() as session:
                async with session.get(audio_url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    if resp.status != 200:
                        raise RuntimeError(f"Failed to download audio: HTTP {resp.status}")
                    audio_data = await resp.read()

            path = f"calls/audio/{conversation_id[:4]}/{conversation_id}.mp3"
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None, self._do_upload, path, audio_data, "audio/mpeg"
            )
            return f"gs://{self._bucket_name}/{path}"

    def _do_upload(self, path: str, data: bytes, content_type: str) -> None:
        blob = self._bucket.blob(path)
        blob.upload_from_string(data, content_type=content_type)
