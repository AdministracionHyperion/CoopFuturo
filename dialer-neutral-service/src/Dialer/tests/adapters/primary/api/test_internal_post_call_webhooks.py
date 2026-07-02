from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from adapters.primary.api.routes.internal_post_call_webhooks import (
    reset_private_post_call_webhook_state_for_tests,
    router as private_webhooks_router,
    set_provider_webhook_event_store_for_tests,
)
from core.domain.post_call import (
    InMemoryProviderWebhookEventStore,
    build_synthetic_webhook_signature,
)


FIXTURE_DIR = Path(__file__).resolve().parents[3] / "fixtures" / "webhook"
SIGNING_MATERIAL = "<TEST_ONLY_PRIVATE_WEBHOOK_SIGNING_MATERIAL>"
REAL_SIGNING_MATERIAL = "redacted-real-provider-webhook-signing-material"


def _client(runtime_config: dict[str, Any] | None = None) -> TestClient:
    app = FastAPI()
    app.state.runtime_config = runtime_config or {
        "APP_ENV": "staging",
        "DIALER_WEBHOOK_STAGING_SYNTHETIC_ENABLED": "true",
        "DIALER_WEBHOOK_PUBLIC_ENABLED": "false",
        "DIALER_WEBHOOK_TEST_ONLY_SIGNING_MATERIAL": SIGNING_MATERIAL,
    }
    app.include_router(private_webhooks_router)
    return TestClient(app)


def _public_synthetic_config(**overrides: str) -> dict[str, str]:
    config = {
        "APP_ENV": "staging",
        "DIALER_WEBHOOK_STAGING_SYNTHETIC_ENABLED": "true",
        "DIALER_WEBHOOK_PUBLIC_ENABLED": "true",
        "DIALER_WEBHOOK_TEST_ONLY_SIGNING_MATERIAL": SIGNING_MATERIAL,
        "WEBHOOK_METADATA_ONLY_MODE": "true",
        "TRANSCRIPT_QA_ENABLED": "false",
        "AUDIO_CAPTURE_ENABLED": "false",
        "RAW_PAYLOAD_PERSISTENCE": "false",
        "DIALER_PROVIDER_EGRESS_ENABLED": "false",
        "DIALER_LIVE_DISPATCH_ENABLED": "false",
    }
    config.update(overrides)
    return config


def _public_real_provider_config(**overrides: str) -> dict[str, str]:
    config = _public_synthetic_config(
        DIALER_WEBHOOK_REAL_PROVIDER_ENABLED="true",
    )
    config["ELEVENLABS_" + "WEBHOOK_" + "SECRET"] = REAL_SIGNING_MATERIAL
    config.update(overrides)
    return config


def _fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def _body(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _headers(
    payload: dict[str, Any],
    *,
    timestamp: int | None = None,
    signature: str | None = None,
    idempotency_key: str | None = None,
    event_id: str | None = None,
) -> dict[str, str]:
    body = _body(payload)
    signature_header = signature or build_synthetic_webhook_signature(
        body,
        signing_material=SIGNING_MATERIAL,
        timestamp=timestamp,
    )
    ts = next(
        part[2:]
        for part in signature_header.split(",")
        if part.startswith("t=")
    )
    digest = next(
        part[3:]
        for part in signature_header.split(",")
        if part.startswith("v0=")
    )
    resolved_event_id = (
        event_id if event_id is not None else str(payload["event_id"])
    )
    resolved_idempotency_key = (
        idempotency_key
        if idempotency_key is not None
        else str(payload["idempotency_key"])
    )
    headers = {
        "X-Hyperion-Webhook-Timestamp": ts,
        "X-Hyperion-Webhook-Signature": digest,
        "X-Hyperion-Webhook-Event-Id": resolved_event_id,
    }
    if resolved_idempotency_key:
        headers["Idempotency-Key"] = resolved_idempotency_key
    return headers


def _real_provider_headers(
    payload: dict[str, Any],
    *,
    timestamp: int | None = None,
    signature: str | None = None,
) -> dict[str, str]:
    body = _body(payload)
    signature_header = signature or build_synthetic_webhook_signature(
        body,
        signing_material=REAL_SIGNING_MATERIAL,
        timestamp=timestamp,
    )
    return {"ElevenLabs-Signature": signature_header}


def _real_provider_payload() -> dict[str, Any]:
    return {
        "event_type": "call_initiation_failure",
        "event_id": "evt_provider_reference_should_be_hashed",
        "conversation_id": "conv_TEST_PROVIDER_REFERENCE_123456789",
        "status": "failed",
        "failure_reason": "provider_route_unavailable",
        "data": {
            "conversation_id": "conv_TEST_PROVIDER_REFERENCE_123456789",
            "duration_seconds": 0,
            "end_reason": "call_initiation_failure",
            "transcript": "Synthetic provider transcript must not be returned",
            "audio_url": "SYNTHETIC_AUDIO_REFERENCE",
            "summary": "Synthetic provider summary must not be returned",
            "analysis": {"sentiment": "synthetic"},
            "to_number": "SYNTHETIC_PHONE_REFERENCE",
            "agent_id": "agent_TEST_PROVIDER_REFERENCE_123456789",
            "phone_number_id": "phnum_TEST_PROVIDER_REFERENCE_123456789",
            "api_key": "xi_synthetic_key_value_not_real_123456",
        },
    }


def _post(client: TestClient, payload: dict[str, Any], headers: dict[str, str]):
    return client.post(
        "/internal/hyperion/webhooks/elevenlabs/post-call",
        content=_body(payload),
        headers=headers,
    )


def setup_function() -> None:
    reset_private_post_call_webhook_state_for_tests()


def test_valid_synthetic_event_is_accepted_and_metadata_only() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    response = _post(_client(), payload, _headers(payload))

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "accepted"
    assert body["private_endpoint"] is True
    assert body["public_webhook"] is False
    assert body["real_provider_webhook"] is False
    assert body["provider_egress"] is False
    assert body["live_calls"] is False
    assert body["sanitized"]["webhook_policy"]["metadata_only"] is True


def test_missing_signature_is_rejected() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    headers = _headers(payload)
    headers.pop("X-Hyperion-Webhook-Signature")

    response = _post(_client(), payload, headers)

    assert response.status_code == 401
    assert response.json()["detail"] == "missing_signature"


def test_invalid_signature_is_rejected() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    headers = _headers(payload)
    headers["X-Hyperion-Webhook-Signature"] = "bad"

    response = _post(_client(), payload, headers)

    assert response.status_code == 401
    assert response.json()["detail"] == "invalid_signature"


def test_stale_timestamp_is_rejected() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    old_timestamp = int(time.time()) - 1_000

    response = _post(_client(), payload, _headers(payload, timestamp=old_timestamp))

    assert response.status_code == 401
    assert response.json()["detail"] == "stale_signature"


def test_missing_idempotency_key_is_rejected() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    payload = dict(payload)
    payload.pop("idempotency_key")

    response = _post(_client(), payload, _headers(payload, idempotency_key=""))

    assert response.status_code == 400
    assert response.json()["detail"] == "missing_idempotency_key"


def test_same_idempotency_key_same_payload_replays() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    client = _client()

    first = _post(client, payload, _headers(payload))
    second = _post(client, payload, _headers(payload))

    assert first.status_code == 202
    assert second.status_code == 200
    assert second.json()["status"] == "replayed"
    assert second.json()["reason"] == "idempotency_replay"


def test_same_idempotency_key_different_payload_conflicts() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    changed = dict(payload)
    changed["status"] = "failed"
    client = _client()

    first = _post(client, payload, _headers(payload))
    second = _post(client, changed, _headers(changed))

    assert first.status_code == 202
    assert second.status_code == 409
    assert second.json()["detail"] == "idempotency_conflict"


def test_replayed_event_id_with_new_idempotency_is_rejected() -> None:
    payload = _fixture("replay_event.synthetic.json")
    second_payload = dict(payload)
    second_payload["idempotency_key"] = "webhook-private-replay-002"
    client = _client()

    first = _post(client, payload, _headers(payload))
    second = _post(client, second_payload, _headers(second_payload))

    assert first.status_code == 202
    assert second.status_code == 409
    assert second.json()["detail"] == "replayed_event_id"


def test_transcript_audio_pii_and_provider_ids_are_stripped() -> None:
    payload = _fixture("with_transcript_audio_pii.synthetic.json")

    response = _post(_client(), payload, _headers(payload))

    assert response.status_code == 202
    sanitized = response.json()["sanitized"]
    blocked_content = set(sanitized["blocked_content"])
    blocked_sensitive = set(sanitized["blocked_sensitive"])
    assert {
        "transcript",
        "audio_url",
        "audio",
        "summary",
        "analysis",
        "raw_payload",
    }.issubset(blocked_content)
    assert {
        "to_number",
        "from_number",
        "ddi",
        "agent_id",
        "phone_number_id",
        "provider_id",
        "api_key",
        "sip_password",
    }.issubset(blocked_sensitive)
    assert "Synthetic transcript content" not in json.dumps(sanitized)


def test_endpoint_disabled_outside_staging_synthetic_mode() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    client = _client(
        {
            "APP_ENV": "production",
            "DIALER_WEBHOOK_STAGING_SYNTHETIC_ENABLED": "true",
            "DIALER_WEBHOOK_PUBLIC_ENABLED": "false",
            "DIALER_WEBHOOK_TEST_ONLY_SIGNING_MATERIAL": SIGNING_MATERIAL,
        }
    )

    response = _post(client, payload, _headers(payload))

    assert response.status_code == 403
    assert response.json()["detail"] == "private_webhook_staging_synthetic_mode_required"


def test_public_synthetic_staging_mode_is_accepted_and_metadata_only() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    client = _client(_public_synthetic_config())

    response = _post(client, payload, _headers(payload))

    assert response.status_code == 202
    body = response.json()
    assert body["private_endpoint"] is False
    assert body["public_webhook"] is True
    assert body["real_provider_webhook"] is False
    assert body["provider_egress"] is False
    assert body["live_calls"] is False
    assert body["sanitized"]["webhook_policy"]["metadata_only"] is True


def test_public_webhook_requires_synthetic_mode() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    client = _client(
        _public_synthetic_config(DIALER_WEBHOOK_STAGING_SYNTHETIC_ENABLED="false")
    )

    response = _post(client, payload, _headers(payload))

    assert response.status_code == 403
    assert response.json()["detail"] == "private_webhook_staging_synthetic_disabled"


def test_public_webhook_requires_metadata_only_mode() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    client = _client(_public_synthetic_config(WEBHOOK_METADATA_ONLY_MODE="false"))

    response = _post(client, payload, _headers(payload))

    assert response.status_code == 403
    assert response.json()["detail"] == "metadata_only_mode_required"


def test_public_webhook_rejects_transcript_audio_raw_and_live_flags() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    cases = [
        ("TRANSCRIPT_QA_ENABLED", "transcript_qa_must_remain_disabled"),
        ("AUDIO_CAPTURE_ENABLED", "audio_capture_must_remain_disabled"),
        ("RAW_PAYLOAD_PERSISTENCE", "raw_payload_persistence_must_remain_disabled"),
        ("DIALER_PROVIDER_EGRESS_ENABLED", "provider_egress_must_remain_disabled"),
        ("DIALER_LIVE_DISPATCH_ENABLED", "live_dispatch_must_remain_disabled"),
    ]

    for key, reason in cases:
        reset_private_post_call_webhook_state_for_tests()
        client = _client(_public_synthetic_config(**{key: "true"}))
        response = _post(client, payload, _headers(payload))

        assert response.status_code == 403
        assert response.json()["detail"] == reason


def test_real_provider_public_metadata_only_mode_accepts_signed_payload() -> None:
    payload = _real_provider_payload()
    client = _client(_public_real_provider_config())

    response = _post(client, payload, _real_provider_headers(payload))

    assert response.status_code == 200
    body = response.json()
    assert body["synthetic"] is False
    assert body["private_endpoint"] is False
    assert body["public_webhook"] is True
    assert body["real_provider_webhook"] is True
    assert body["provider_egress"] is False
    assert body["live_calls"] is False
    assert body["sanitized"]["webhook_policy"]["metadata_only"] is True
    assert body["sanitized"]["webhook_policy"]["synthetic_only"] is False
    assert body["sanitized"]["webhook_policy"]["real_provider_webhook_allowed"] is True


def test_real_provider_webhook_requires_enable_flag() -> None:
    payload = _real_provider_payload()
    client = _client(
        _public_real_provider_config(DIALER_WEBHOOK_REAL_PROVIDER_ENABLED="false")
    )

    response = _post(client, payload, _real_provider_headers(payload))

    assert response.status_code == 403
    assert response.json()["detail"] == "real_provider_webhook_disabled"


def test_real_provider_webhook_requires_staging_environment() -> None:
    payload = _real_provider_payload()
    client = _client(_public_real_provider_config(APP_ENV="production"))

    response = _post(client, payload, _real_provider_headers(payload))

    assert response.status_code == 403
    assert response.json()["detail"] == "real_provider_webhook_staging_mode_required"


def test_real_provider_webhook_requires_real_signing_material() -> None:
    payload = _real_provider_payload()
    client = _client(
        _public_real_provider_config(
            **{"ELEVENLABS_" + "WEBHOOK_" + "SECRET": "TEST_ONLY_material"}
        )
    )

    response = _post(client, payload, _real_provider_headers(payload))

    assert response.status_code == 503
    assert response.json()["detail"] == "real_provider_webhook_secret_must_not_be_test_only"


def test_real_provider_webhook_rejects_missing_and_invalid_signature() -> None:
    payload = _real_provider_payload()
    client = _client(_public_real_provider_config())

    missing = _post(client, payload, {})
    invalid = _post(
        client,
        payload,
        _real_provider_headers(payload, signature="t=1,v0=bad"),
    )

    assert missing.status_code == 401
    assert missing.json()["detail"] == "missing_signature"
    assert invalid.status_code == 401
    assert invalid.json()["detail"] in {"invalid_signature", "stale_signature"}


def test_real_provider_webhook_rejects_unsafe_public_flags() -> None:
    payload = _real_provider_payload()
    cases = [
        ("TRANSCRIPT_QA_ENABLED", "transcript_qa_must_remain_disabled"),
        ("AUDIO_CAPTURE_ENABLED", "audio_capture_must_remain_disabled"),
        ("RAW_PAYLOAD_PERSISTENCE", "raw_payload_persistence_must_remain_disabled"),
        ("DIALER_PROVIDER_EGRESS_ENABLED", "provider_egress_must_remain_disabled"),
        ("DIALER_LIVE_DISPATCH_ENABLED", "live_dispatch_must_remain_disabled"),
    ]

    for key, reason in cases:
        reset_private_post_call_webhook_state_for_tests()
        client = _client(_public_real_provider_config(**{key: "true"}))
        response = _post(client, payload, _real_provider_headers(payload))

        assert response.status_code == 403
        assert response.json()["detail"] == reason


def test_real_provider_webhook_strips_content_sensitive_values_and_ids() -> None:
    payload = _real_provider_payload()

    response = _post(
        _client(_public_real_provider_config()),
        payload,
        _real_provider_headers(payload),
    )

    assert response.status_code == 200
    sanitized = response.json()["sanitized"]
    serialized = json.dumps(sanitized)
    blocked_content = set(sanitized["blocked_content"])
    blocked_sensitive = set(sanitized["blocked_sensitive"])
    assert {
        "data.transcript",
        "data.audio_url",
        "data.summary",
        "data.analysis",
    }.issubset(blocked_content)
    assert {
        "conversation_id",
        "data.conversation_id",
        "data.to_number",
        "data.agent_id",
        "data.phone_number_id",
        "data.api_key",
    }.issubset(blocked_sensitive)
    assert "Synthetic provider transcript" not in serialized
    assert "conv_TEST_PROVIDER_REFERENCE" not in serialized
    assert "SYNTHETIC_PHONE_REFERENCE" not in serialized


def test_real_provider_webhook_derives_idempotency_from_safe_hash() -> None:
    payload = _real_provider_payload()
    changed = dict(payload)
    changed["failure_reason"] = "different_synthetic_failure"
    client = _client(_public_real_provider_config())

    first = _post(client, payload, _real_provider_headers(payload))
    second = _post(client, changed, _real_provider_headers(changed))

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["detail"] == "idempotency_conflict"


def test_real_provider_webhook_rejects_unsupported_event_type() -> None:
    payload = _real_provider_payload()
    payload["event_type"] = "post_call_transcription"
    client = _client(_public_real_provider_config())

    response = _post(client, payload, _real_provider_headers(payload))

    assert response.status_code == 400
    assert response.json()["detail"] == "unsupported_provider_event_type"


def test_real_provider_webhook_durable_store_persists_metadata_only() -> None:
    store = InMemoryProviderWebhookEventStore()
    set_provider_webhook_event_store_for_tests(store)
    payload = _real_provider_payload()

    response = _post(
        _client(_public_real_provider_config()),
        payload,
        _real_provider_headers(payload),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["durable_event"]["persisted"] is True
    assert body["durable_event"]["event_type"] == "call_initiation_failure"
    assert body["durable_event"]["audit_record_created"] is True
    assert body["durable_event"]["raw_payload_persisted"] is False
    records = store.records()
    assert len(records) == 1
    record = records[0]
    assert record.event_type == "call_initiation_failure"
    assert record.processing_status == "stored"
    assert record.failure_reason_class == "provider_route_unavailable"
    serialized = json.dumps(record.sanitized_metadata)
    assert "Synthetic provider transcript" not in serialized
    assert "conv_TEST_PROVIDER_REFERENCE" not in serialized
    assert "SYNTHETIC_PHONE_REFERENCE" not in serialized


def test_real_provider_webhook_durable_store_replays_same_payload() -> None:
    store = InMemoryProviderWebhookEventStore()
    set_provider_webhook_event_store_for_tests(store)
    payload = _real_provider_payload()
    client = _client(_public_real_provider_config())

    first = _post(client, payload, _real_provider_headers(payload))
    second = _post(client, payload, _real_provider_headers(payload))

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["status"] == "replayed"
    assert second.json()["durable_event"]["replay_status"] == "replayed"
    assert len(store.records()) == 1


def test_real_provider_webhook_durable_store_conflicts_on_different_payload() -> None:
    store = InMemoryProviderWebhookEventStore()
    set_provider_webhook_event_store_for_tests(store)
    payload = _real_provider_payload()
    changed = dict(payload)
    changed["failure_reason"] = "different_synthetic_failure"
    client = _client(_public_real_provider_config())

    first = _post(client, payload, _real_provider_headers(payload))
    second = _post(client, changed, _real_provider_headers(changed))

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["detail"] == "idempotency_conflict"
    assert len(store.records()) == 1


def test_real_provider_webhook_durable_store_error_is_safe() -> None:
    class FailingStore:
        async def record_event(self, **_: Any) -> None:
            raise RuntimeError("database details must not leak")

    set_provider_webhook_event_store_for_tests(FailingStore())
    payload = _real_provider_payload()

    response = _post(
        _client(_public_real_provider_config()),
        payload,
        _real_provider_headers(payload),
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "provider_webhook_event_store_error"
    assert "database details" not in json.dumps(response.json())
