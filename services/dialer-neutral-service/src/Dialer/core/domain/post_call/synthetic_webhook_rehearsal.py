"""Synthetic post-call webhook rehearsal orchestration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .post_call_webhook_sanitizer import sanitize_post_call_webhook_payload
from .webhook_idempotency import InMemoryWebhookIdempotencyStore
from .webhook_replay_guard import InMemoryWebhookReplayGuard
from .webhook_signature import verify_synthetic_webhook_signature


@dataclass(frozen=True, slots=True)
class SyntheticWebhookResult:
    accepted: bool
    reason: str
    replayed: bool = False
    conflict: bool = False
    sanitized: dict[str, Any] | None = None


class SyntheticPostCallWebhookProcessor:
    """Validate and sanitize one synthetic webhook payload at a time."""

    def __init__(
        self,
        *,
        signing_material: str,
        replay_guard: InMemoryWebhookReplayGuard | None = None,
        idempotency_store: InMemoryWebhookIdempotencyStore | None = None,
    ) -> None:
        self._signing_material = signing_material
        self._replay_guard = replay_guard or InMemoryWebhookReplayGuard()
        self._idempotency_store = idempotency_store or InMemoryWebhookIdempotencyStore()

    def process(
        self,
        payload: dict[str, Any],
        *,
        signature_header: str | None,
        now: int | None = None,
    ) -> SyntheticWebhookResult:
        body = canonical_body(payload)
        signature = verify_synthetic_webhook_signature(
            body,
            signature_header,
            signing_material=self._signing_material,
            now=now,
        )
        if not signature.accepted:
            return SyntheticWebhookResult(False, signature.reason)

        idempotency_key = payload.get("idempotency_key")
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            return SyntheticWebhookResult(False, "missing_idempotency_key")

        sanitized = sanitize_post_call_webhook_payload(payload)
        idem = self._idempotency_store.claim(
            idempotency_key=idempotency_key,
            request_payload=payload,
            response=sanitized,
        )
        if not idem.accepted:
            return SyntheticWebhookResult(
                accepted=False,
                reason=idem.reason,
                conflict=idem.conflict,
            )
        if idem.replayed:
            return SyntheticWebhookResult(
                accepted=True,
                reason=idem.reason,
                replayed=True,
                sanitized=idem.response,
            )

        replay = self._replay_guard.claim_event(_event_id(payload))
        if not replay.accepted:
            return SyntheticWebhookResult(False, replay.reason)

        return SyntheticWebhookResult(
            accepted=True,
            reason="accepted",
            sanitized=sanitized,
        )


def canonical_body(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _event_id(payload: dict[str, Any]) -> str | None:
    value = payload.get("event_id")
    return value if isinstance(value, str) else None
