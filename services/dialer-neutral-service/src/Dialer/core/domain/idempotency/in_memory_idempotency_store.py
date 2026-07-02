"""In-memory idempotency store for tests and sanitized local runtime."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from core.domain.idempotency.idempotency_record import (
    IdempotencyRecord,
    IdempotencyStatus,
)
from core.ports.i_idempotency_store import IIdempotencyStore


class InMemoryIdempotencyStore(IIdempotencyStore):
    """Small process-local implementation of the idempotency store port.

    This is suitable for unit tests and the sanitized snapshot. Production
    must use a persistent store after the SQL migration is applied and
    operationally approved.
    """

    def __init__(self) -> None:
        self._records: dict[tuple[str, str], IdempotencyRecord] = {}

    async def claim_key(
        self,
        *,
        idempotency_key: str,
        scope: str,
        request_hash: str,
        expires_at: datetime,
    ) -> IdempotencyRecord:
        key = (scope, idempotency_key)
        existing = self._records.get(key)
        now = datetime.now(timezone.utc)
        if existing and existing.expires_at > now:
            return existing

        record = IdempotencyRecord(
            id=str(uuid4()),
            idempotency_key=idempotency_key,
            scope=scope,
            status=IdempotencyStatus.CLAIMED,
            request_hash=request_hash,
            response_json=None,
            created_at=now,
            updated_at=now,
            expires_at=expires_at,
        )
        self._records[key] = record
        return record

    async def mark_completed(
        self,
        *,
        scope: str,
        idempotency_key: str,
        response_json: dict[str, Any],
    ) -> IdempotencyRecord:
        return self._mark(
            scope=scope,
            idempotency_key=idempotency_key,
            status=IdempotencyStatus.COMPLETED,
            response_json=response_json,
        )

    async def mark_failed(
        self,
        *,
        scope: str,
        idempotency_key: str,
        response_json: dict[str, Any] | None = None,
    ) -> IdempotencyRecord:
        return self._mark(
            scope=scope,
            idempotency_key=idempotency_key,
            status=IdempotencyStatus.FAILED,
            response_json=response_json,
        )

    async def find_existing(
        self,
        *,
        scope: str,
        idempotency_key: str,
    ) -> IdempotencyRecord | None:
        return self._records.get((scope, idempotency_key))

    def reset(self) -> None:
        self._records.clear()

    def _mark(
        self,
        *,
        scope: str,
        idempotency_key: str,
        status: IdempotencyStatus,
        response_json: dict[str, Any] | None,
    ) -> IdempotencyRecord:
        key = (scope, idempotency_key)
        existing = self._records.get(key)
        if not existing:
            raise KeyError("idempotency key not found")

        updated = replace(
            existing,
            status=status,
            response_json=response_json,
            updated_at=datetime.now(timezone.utc),
        )
        self._records[key] = updated
        return updated
