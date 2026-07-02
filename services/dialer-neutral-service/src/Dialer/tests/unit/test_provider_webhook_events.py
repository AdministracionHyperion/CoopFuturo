from __future__ import annotations

import json
from dataclasses import asdict

import pytest

from core.domain.post_call import (
    InMemoryProviderWebhookEventStore,
    build_provider_webhook_event,
    normalise_provider_event_type,
    sanitize_post_call_webhook_payload,
)
from core.domain.post_call.provider_webhook_events import ProviderWebhookEventType


def _payload() -> dict:
    return {
        "event_type": "call_initiation_failure",
        "event_id": "evt_TEST_PROVIDER_REFERENCE_123456789",
        "idempotency_key": "idem-test-provider-failure-001",
        "status": "failed",
        "provider_status_class": "4xx",
        "failure_reason": "provider_route_unavailable",
        "conversation_id": "conv_TEST_PROVIDER_REFERENCE_123456789",
        "data": {
            "duration_seconds": 0,
            "end_reason": "call_initiation_failure",
            "transcript": "Synthetic provider transcript must be stripped",
            "audio_url": "SYNTHETIC_AUDIO_REFERENCE",
            "summary": "Synthetic summary must be stripped",
            "analysis": {"synthetic": True},
            "to_number": "SYNTHETIC_PHONE_REFERENCE",
            "agent_id": "agent_TEST_PROVIDER_REFERENCE_123456789",
            "phone_number_id": "phnum_TEST_PROVIDER_REFERENCE_123456789",
            "api_key": "xi_synthetic_key_value_not_real_123456",
        },
    }


def _response() -> dict:
    return {
        "status": "accepted",
        "provider_egress": False,
        "live_calls": False,
        "sanitized": sanitize_post_call_webhook_payload(_payload()),
    }


@pytest.mark.asyncio
async def test_metadata_only_event_is_stored_without_raw_values() -> None:
    payload = _payload()
    sanitized = sanitize_post_call_webhook_payload(payload)
    store = InMemoryProviderWebhookEventStore()

    result = await store.record_event(
        event_id=str(payload["event_id"]),
        idempotency_key=str(payload["idempotency_key"]),
        event_type=str(payload["event_type"]),
        request_payload=payload,
        response=_response(),
        sanitized=sanitized,
    )

    assert result.accepted is True
    assert result.audit_record_created is True
    records = store.records()
    assert len(records) == 1
    event = records[0]
    assert event.event_type == "call_initiation_failure"
    assert event.failure_reason_class == "provider_route_unavailable"
    assert event.agent_ref_present is True
    assert event.phone_ref_present is True
    assert event.conversation_ref_present is True
    serialized = json.dumps(event.sanitized_metadata)
    assert "Synthetic provider transcript" not in serialized
    assert "SYNTHETIC_PHONE_REFERENCE" not in serialized
    assert "conv_TEST_PROVIDER_REFERENCE" not in serialized
    assert "xi_synthetic_key_value" not in serialized


@pytest.mark.asyncio
async def test_same_idempotency_same_payload_replays_same_response() -> None:
    payload = _payload()
    sanitized = sanitize_post_call_webhook_payload(payload)
    response = _response()
    store = InMemoryProviderWebhookEventStore()

    first = await store.record_event(
        event_id=str(payload["event_id"]),
        idempotency_key=str(payload["idempotency_key"]),
        event_type=str(payload["event_type"]),
        request_payload=payload,
        response=response,
        sanitized=sanitized,
    )
    second = await store.record_event(
        event_id=str(payload["event_id"]),
        idempotency_key=str(payload["idempotency_key"]),
        event_type=str(payload["event_type"]),
        request_payload=dict(payload),
        response=response,
        sanitized=sanitized,
    )

    assert first.accepted is True
    assert second.accepted is True
    assert second.replayed is True
    assert second.reason == "idempotency_replay"
    assert second.response == response
    assert len(store.records()) == 1


@pytest.mark.asyncio
async def test_same_idempotency_different_payload_conflicts() -> None:
    payload = _payload()
    changed = dict(payload)
    changed["failure_reason"] = "different_synthetic_failure"
    store = InMemoryProviderWebhookEventStore()

    first = await store.record_event(
        event_id=str(payload["event_id"]),
        idempotency_key=str(payload["idempotency_key"]),
        event_type=str(payload["event_type"]),
        request_payload=payload,
        response=_response(),
        sanitized=sanitize_post_call_webhook_payload(payload),
    )
    second = await store.record_event(
        event_id=str(changed["event_id"]),
        idempotency_key=str(changed["idempotency_key"]),
        event_type=str(changed["event_type"]),
        request_payload=changed,
        response=_response(),
        sanitized=sanitize_post_call_webhook_payload(changed),
    )

    assert first.accepted is True
    assert second.conflict is True
    assert second.reason == "idempotency_conflict"
    assert len(store.records()) == 1


@pytest.mark.asyncio
async def test_same_event_id_new_idempotency_is_replay_conflict() -> None:
    payload = _payload()
    replay = dict(payload)
    replay["idempotency_key"] = "idem-test-provider-failure-002"
    store = InMemoryProviderWebhookEventStore()

    await store.record_event(
        event_id=str(payload["event_id"]),
        idempotency_key=str(payload["idempotency_key"]),
        event_type=str(payload["event_type"]),
        request_payload=payload,
        response=_response(),
        sanitized=sanitize_post_call_webhook_payload(payload),
    )
    second = await store.record_event(
        event_id=str(replay["event_id"]),
        idempotency_key=str(replay["idempotency_key"]),
        event_type=str(replay["event_type"]),
        request_payload=replay,
        response=_response(),
        sanitized=sanitize_post_call_webhook_payload(replay),
    )

    assert second.conflict is True
    assert second.reason == "replayed_event_id"
    assert len(store.records()) == 1


def test_provider_event_type_classification_is_narrow() -> None:
    assert (
        normalise_provider_event_type("call_initiation_failure")
        is ProviderWebhookEventType.CALL_INITIATION_FAILURE
    )
    assert (
        normalise_provider_event_type("post_call_transcription")
        is ProviderWebhookEventType.UNKNOWN
    )


def test_build_event_never_carries_full_payload() -> None:
    payload = _payload()
    event = build_provider_webhook_event(
        event_id=str(payload["event_id"]),
        idempotency_key=str(payload["idempotency_key"]),
        event_type=str(payload["event_type"]),
        request_payload=payload,
        sanitized=sanitize_post_call_webhook_payload(payload),
    )

    event_dict = asdict(event)
    serialized = json.dumps(event_dict, default=str)
    assert event.sanitized_metadata["policy"]["raw_payload_allowed"] is False
    assert "transcript must be stripped" not in serialized
    assert "SYNTHETIC_AUDIO_REFERENCE" not in serialized
    assert "agent_TEST_PROVIDER_REFERENCE" not in serialized
