"""Persistable idempotency record shape."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any


class IdempotencyStatus(StrEnum):
    CLAIMED = "claimed"
    COMPLETED = "completed"
    FAILED = "failed"
    EXPIRED = "expired"


@dataclass(frozen=True, slots=True)
class IdempotencyRecord:
    id: str
    idempotency_key: str
    scope: str
    status: IdempotencyStatus
    request_hash: str
    response_json: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime
    expires_at: datetime
