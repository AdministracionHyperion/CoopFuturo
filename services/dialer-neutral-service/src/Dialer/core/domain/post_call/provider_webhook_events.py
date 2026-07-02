"""Durable metadata-only provider webhook event model."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Protocol

from core.domain.idempotency.request_hash import compute_request_hash


class ProviderWebhookEventType(StrEnum):
    CALL_INITIATION_FAILURE = "call_initiation_failure"
    UNKNOWN = "unknown"


class ProviderWebhookEventStatus(StrEnum):
    ACCEPTED = "accepted"
    REPLAYED = "replayed"
    IDEMPOTENCY_CONFLICT = "idempotency_conflict"
    REPLAY_CONFLICT = "replayed_event_id"
    STORAGE_ERROR = "storage_error"


@dataclass(frozen=True, slots=True)
class SanitizedProviderWebhookPayload:
    allowed_metadata: dict[str, Any]
    blocked_content: list[str]
    blocked_sensitive: list[str]
    sanitized_payload_version: str = "provider-webhook-metadata-v1"


@dataclass(frozen=True, slots=True)
class ProviderWebhookEvent:
    event_id_hash: str
    idempotency_key_hash: str
    request_hash: str
    event_type: str
    provider_status_class: str | None
    call_status: str | None
    failure_reason_class: str | None
    timestamp_received: datetime
    provider_timestamp: str | None
    agent_ref_present: bool
    phone_ref_present: bool
    conversation_ref_present: bool
    sanitized_payload_version: str
    replay_status: str
    idempotency_status: str
    processing_status: str
    error_class: str | None
    sanitized_metadata: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ProviderWebhookEventAuditRecord:
    event_id_hash: str
    idempotency_key_hash: str
    action: str
    status: str
    error_class: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ProviderWebhookEventStoreResult:
    accepted: bool
    replayed: bool
    conflict: bool
    reason: str
    event: ProviderWebhookEvent | None = None
    response: dict[str, Any] | None = None
    audit_record_created: bool = False


class ProviderWebhookEventStore(Protocol):
    async def record_event(
        self,
        *,
        event_id: str,
        idempotency_key: str,
        event_type: str,
        request_payload: dict[str, Any],
        response: dict[str, Any],
        sanitized: dict[str, Any],
    ) -> ProviderWebhookEventStoreResult:
        """Persist one metadata-only provider webhook event or return replay/conflict."""


class InMemoryProviderWebhookEventStore:
    """Process-local metadata-only event store for tests and rehearsals."""

    def __init__(self) -> None:
        self._events_by_event_hash: dict[str, ProviderWebhookEvent] = {}
        self._idempotency: dict[str, tuple[str, ProviderWebhookEvent, dict[str, Any]]] = {}
        self._audit_records: list[ProviderWebhookEventAuditRecord] = []

    async def record_event(
        self,
        *,
        event_id: str,
        idempotency_key: str,
        event_type: str,
        request_payload: dict[str, Any],
        response: dict[str, Any],
        sanitized: dict[str, Any],
    ) -> ProviderWebhookEventStoreResult:
        event_id_hash = safe_hash(event_id)
        idempotency_key_hash = safe_hash(idempotency_key)
        request_hash = compute_request_hash(request_payload)

        existing_idempotency = self._idempotency.get(idempotency_key_hash)
        if existing_idempotency:
            existing_hash, existing_event, existing_response = existing_idempotency
            if existing_hash != request_hash:
                self._audit(
                    event_id_hash,
                    idempotency_key_hash,
                    action="idempotency_conflict",
                    status=ProviderWebhookEventStatus.IDEMPOTENCY_CONFLICT,
                )
                return ProviderWebhookEventStoreResult(
                    accepted=False,
                    replayed=False,
                    conflict=True,
                    reason=ProviderWebhookEventStatus.IDEMPOTENCY_CONFLICT.value,
                    event=existing_event,
                    audit_record_created=True,
                )
            self._audit(
                event_id_hash,
                idempotency_key_hash,
                action="idempotency_replay",
                status=ProviderWebhookEventStatus.REPLAYED,
            )
            return ProviderWebhookEventStoreResult(
                accepted=True,
                replayed=True,
                conflict=False,
                reason="idempotency_replay",
                event=existing_event,
                response=existing_response,
                audit_record_created=True,
            )

        existing_event = self._events_by_event_hash.get(event_id_hash)
        if existing_event:
            self._audit(
                event_id_hash,
                idempotency_key_hash,
                action="replayed_event_id",
                status=ProviderWebhookEventStatus.REPLAY_CONFLICT,
            )
            return ProviderWebhookEventStoreResult(
                accepted=False,
                replayed=False,
                conflict=True,
                reason=ProviderWebhookEventStatus.REPLAY_CONFLICT.value,
                event=existing_event,
                audit_record_created=True,
            )

        event = build_provider_webhook_event(
            event_id=event_id,
            idempotency_key=idempotency_key,
            request_payload=request_payload,
            event_type=event_type,
            sanitized=sanitized,
            request_hash=request_hash,
        )
        self._events_by_event_hash[event.event_id_hash] = event
        self._idempotency[event.idempotency_key_hash] = (
            event.request_hash,
            event,
            response,
        )
        self._audit(
            event.event_id_hash,
            event.idempotency_key_hash,
            action="accepted",
            status=ProviderWebhookEventStatus.ACCEPTED,
        )
        return ProviderWebhookEventStoreResult(
            accepted=True,
            replayed=False,
            conflict=False,
            reason="accepted",
            event=event,
            response=response,
            audit_record_created=True,
        )

    def records(self) -> list[ProviderWebhookEvent]:
        return list(self._events_by_event_hash.values())

    def audit_records(self) -> list[ProviderWebhookEventAuditRecord]:
        return list(self._audit_records)

    def reset(self) -> None:
        self._events_by_event_hash.clear()
        self._idempotency.clear()
        self._audit_records.clear()

    def _audit(
        self,
        event_id_hash: str,
        idempotency_key_hash: str,
        *,
        action: str,
        status: ProviderWebhookEventStatus,
        error_class: str | None = None,
    ) -> None:
        self._audit_records.append(
            ProviderWebhookEventAuditRecord(
                event_id_hash=event_id_hash,
                idempotency_key_hash=idempotency_key_hash,
                action=action,
                status=status.value,
                error_class=error_class,
                created_at=datetime.now(timezone.utc),
            )
        )


def build_provider_webhook_event(
    *,
    event_id: str,
    idempotency_key: str,
    request_payload: dict[str, Any],
    event_type: str,
    sanitized: dict[str, Any],
    request_hash: str | None = None,
) -> ProviderWebhookEvent:
    allowed = _allowed_metadata(sanitized)
    payload = SanitizedProviderWebhookPayload(
        allowed_metadata=allowed,
        blocked_content=list(sanitized.get("blocked_content") or []),
        blocked_sensitive=list(sanitized.get("blocked_sensitive") or []),
    )
    return ProviderWebhookEvent(
        event_id_hash=safe_hash(event_id),
        idempotency_key_hash=safe_hash(idempotency_key),
        request_hash=request_hash or compute_request_hash(request_payload),
        event_type=normalise_provider_event_type(event_type).value,
        provider_status_class=_first_allowed(allowed, "provider_status_class", "providerstatusclass"),
        call_status=_first_allowed(allowed, "status", "data_status", "call_status", "callstatus"),
        failure_reason_class=_failure_reason_class(request_payload),
        timestamp_received=datetime.now(timezone.utc),
        provider_timestamp=_first_allowed(
            allowed,
            "timestamp",
            "event_timestamp",
            "data_timestamp",
            "created_at",
            "createdat",
        ),
        agent_ref_present=_contains_key_marker(request_payload, "agent"),
        phone_ref_present=_contains_key_marker(request_payload, "phone"),
        conversation_ref_present=_contains_key_marker(request_payload, "conversation"),
        sanitized_payload_version=payload.sanitized_payload_version,
        replay_status="not_replay",
        idempotency_status="accepted",
        processing_status="stored",
        error_class=None,
        sanitized_metadata={
            "allowed_metadata": payload.allowed_metadata,
            "blocked_content": payload.blocked_content,
            "blocked_sensitive": payload.blocked_sensitive,
            "policy": sanitized.get("policy") or {},
            "webhook_policy": sanitized.get("webhook_policy") or {},
        },
    )


def safe_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def normalise_provider_event_type(value: str | None) -> ProviderWebhookEventType:
    candidate = (value or "").strip().lower()
    if candidate == ProviderWebhookEventType.CALL_INITIATION_FAILURE.value:
        return ProviderWebhookEventType.CALL_INITIATION_FAILURE
    return ProviderWebhookEventType.UNKNOWN


def _allowed_metadata(sanitized: dict[str, Any]) -> dict[str, Any]:
    allowed = sanitized.get("allowed_metadata")
    return dict(allowed) if isinstance(allowed, dict) else {}


def _first_allowed(allowed: dict[str, Any], *keys: str) -> str | None:
    normalised = {_normalise_key(key): value for key, value in allowed.items()}
    for key in keys:
        value = normalised.get(_normalise_key(key))
        if isinstance(value, str) and value.strip():
            return value.strip()[:120]
        if isinstance(value, (int, float, bool)):
            return str(value)
    return None


def _failure_reason_class(payload: dict[str, Any]) -> str | None:
    value = _find_first_text(payload, ("failure_reason", "failureReason", "error_class"))
    if not value:
        return None
    normalised = "".join(ch if ch.isalnum() else "_" for ch in value.lower()).strip("_")
    return normalised[:120] or "unknown"


def _find_first_text(value: Any, keys: tuple[str, ...]) -> str | None:
    if isinstance(value, dict):
        for key, item in value.items():
            if key in keys and isinstance(item, str) and item.strip():
                return item.strip()
            found = _find_first_text(item, keys)
            if found:
                return found
    elif isinstance(value, list):
        for item in value:
            found = _find_first_text(item, keys)
            if found:
                return found
    return None


def _contains_key_marker(value: Any, marker: str) -> bool:
    marker_l = marker.lower()
    if isinstance(value, dict):
        for key, item in value.items():
            if marker_l in str(key).lower():
                return True
            if _contains_key_marker(item, marker):
                return True
    elif isinstance(value, list):
        return any(_contains_key_marker(item, marker) for item in value)
    return False


def _normalise_key(value: str) -> str:
    return "".join(ch for ch in value.lower() if ch.isalnum())
