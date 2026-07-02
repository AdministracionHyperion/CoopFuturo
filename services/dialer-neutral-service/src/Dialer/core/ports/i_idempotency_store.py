"""Port for a persistable idempotency key store."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from core.domain.idempotency.idempotency_record import IdempotencyRecord


class IIdempotencyStore(ABC):
    @abstractmethod
    async def claim_key(
        self,
        *,
        idempotency_key: str,
        scope: str,
        request_hash: str,
        expires_at: datetime,
    ) -> IdempotencyRecord:
        ...

    @abstractmethod
    async def mark_completed(
        self,
        *,
        scope: str,
        idempotency_key: str,
        response_json: dict[str, Any],
    ) -> IdempotencyRecord:
        ...

    @abstractmethod
    async def mark_failed(
        self,
        *,
        scope: str,
        idempotency_key: str,
        response_json: dict[str, Any] | None = None,
    ) -> IdempotencyRecord:
        ...

    @abstractmethod
    async def find_existing(
        self,
        *,
        scope: str,
        idempotency_key: str,
    ) -> IdempotencyRecord | None:
        ...
