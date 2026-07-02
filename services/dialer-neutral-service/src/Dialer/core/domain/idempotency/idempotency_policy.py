"""Reusable idempotency policy for future single-call dispatch paths."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from .idempotency_key import IdempotencyKey
from .idempotency_record import IdempotencyRecord
from .request_hash import compute_request_hash


class IdempotencyConflictError(RuntimeError):
    """Raised when an existing key is reused with a different request."""


class IdempotencyPolicy:
    """Validate, hash, claim, and replay idempotent request contracts."""

    def __init__(self, ttl_seconds: int = 24 * 60 * 60) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self._ttl_seconds = ttl_seconds

    @staticmethod
    def request_hash(payload: dict[str, Any]) -> str:
        return compute_request_hash(payload)

    @staticmethod
    def build_scope(*parts: str | None) -> str:
        cleaned = [
            (part or "default").strip().lower().replace(" ", "-")
            for part in parts
            if part is not None
        ]
        return ":".join(cleaned) or "default"

    async def claim_key(
        self,
        store: Any,
        *,
        idempotency_key: str,
        scope: str,
        request_payload: dict[str, Any],
    ) -> IdempotencyRecord:
        key = IdempotencyKey.validate(idempotency_key)
        request_hash = self.request_hash(request_payload)
        now = datetime.now(timezone.utc)
        existing = await store.find_existing(scope=scope, idempotency_key=key)
        if existing and existing.expires_at > now:
            if existing.request_hash != request_hash:
                raise IdempotencyConflictError(
                    "idempotency key already used for a different request"
                )
            return existing

        record = await store.claim_key(
            idempotency_key=key,
            scope=scope,
            request_hash=request_hash,
            expires_at=now + timedelta(seconds=self._ttl_seconds),
        )
        if record.request_hash != request_hash:
            raise IdempotencyConflictError(
                "idempotency key already used for a different request"
            )
        return record
