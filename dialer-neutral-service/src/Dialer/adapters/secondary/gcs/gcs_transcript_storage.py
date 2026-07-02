"""GCS storage for call transcripts (gzip compressed)."""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
from typing import Any

from google.cloud import storage
from google.oauth2 import service_account

from core.ports.outbound.i_transcript_storage import ITranscriptStorage

logger = logging.getLogger(__name__)


class GCSTranscriptStorage(ITranscriptStorage):
    MAX_CONCURRENT = asyncio.Semaphore(50)

    def __init__(self, credentials_dict: dict, bucket_name: str, project_id: str):
        creds = service_account.Credentials.from_service_account_info(
            credentials_dict,
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        self._client = storage.Client(credentials=creds, project=project_id)
        self._bucket = self._client.bucket(bucket_name)
        self._bucket_name = bucket_name

    async def upload_transcript(
        self,
        conversation_id: str,
        transcript: dict[str, Any] | list[Any],
    ) -> str:
        async with self.MAX_CONCURRENT:
            path = f"calls/transcripts/{conversation_id[:4]}/{conversation_id}.json.gz"
            compressed = gzip.compress(
                json.dumps(transcript, ensure_ascii=False).encode("utf-8")
            )
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None, self._do_upload, path, compressed, "application/gzip"
            )
            return f"gs://{self._bucket_name}/{path}"

    def _do_upload(self, path: str, data: bytes, content_type: str) -> None:
        blob = self._bucket.blob(path)
        blob.upload_from_string(data, content_type=content_type)
