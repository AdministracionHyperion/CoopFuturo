"""Synthetic webhook idempotency model for post-call rehearsals."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.domain.idempotency import IdempotencyKey
from core.domain.idempotency.request_hash import compute_request_hash


@dataclass(frozen=True, slots=True)
class WebhookIdempotencyResult:
    accepted: bool
    replayed: bool
    conflict: bool
    reason: str
    response: dict[str, Any] | None = None


class InMemoryWebhookIdempotencyStore:
    """Small synchronous idempotency store for synthetic webhook rehearsal."""

    def __init__(self) -> None:
        self._records: dict[str, tuple[str, dict[str, Any]]] = {}

    def claim(
        self,
        *,
        idempotency_key: str | None,
        request_payload: dict[str, Any],
        response: dict[str, Any],
    ) -> WebhookIdempotencyResult:
        try:
            key = IdempotencyKey.validate(idempotency_key)
        except ValueError:
            return WebhookIdempotencyResult(
                accepted=False,
                replayed=False,
                conflict=False,
                reason="missing_or_invalid_idempotency_key",
            )

        request_hash = compute_request_hash(request_payload)
        existing = self._records.get(key)
        if existing:
            existing_hash, existing_response = existing
            if existing_hash != request_hash:
                return WebhookIdempotencyResult(
                    accepted=False,
                    replayed=False,
                    conflict=True,
                    reason="idempotency_conflict",
                )
            return WebhookIdempotencyResult(
                accepted=True,
                replayed=True,
                conflict=False,
                reason="idempotency_replay",
                response=existing_response,
            )

        self._records[key] = (request_hash, response)
        return WebhookIdempotencyResult(
            accepted=True,
            replayed=False,
            conflict=False,
            reason="idempotency_accepted",
            response=response,
        )

    def reset(self) -> None:
        self._records.clear()
