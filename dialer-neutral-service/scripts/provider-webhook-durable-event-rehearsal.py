#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "Dialer"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from adapters.primary.api.routes.internal_post_call_webhooks import (  # noqa: E402
    reset_private_post_call_webhook_state_for_tests,
    router,
    set_provider_webhook_event_store_for_tests,
)
from core.domain.post_call import (  # noqa: E402
    InMemoryProviderWebhookEventStore,
    build_synthetic_webhook_signature,
)


SIGNING_MATERIAL = "redacted-real-provider-webhook-signing-material"


def _body(payload: dict) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _headers(payload: dict) -> dict[str, str]:
    return {
        "ElevenLabs-Signature": build_synthetic_webhook_signature(
            _body(payload),
            signing_material=SIGNING_MATERIAL,
        )
    }


def _payload() -> dict:
    return {
        "event_type": "call_initiation_failure",
        "event_id": "evt_TEST_PROVIDER_REFERENCE_123456789",
        "status": "failed",
        "failure_reason": "provider_route_unavailable",
        "conversation_id": "conv_TEST_PROVIDER_REFERENCE_123456789",
        "data": {
            "duration_seconds": 0,
            "end_reason": "call_initiation_failure",
            "transcript": "Synthetic provider transcript must be stripped",
            "audio_url": "SYNTHETIC_AUDIO_REFERENCE",
            "summary": "Synthetic provider summary must be stripped",
            "analysis": {"synthetic": True},
            "to_number": "SYNTHETIC_PHONE_REFERENCE",
            "agent_id": "agent_TEST_PROVIDER_REFERENCE_123456789",
            "phone_number_id": "phnum_TEST_PROVIDER_REFERENCE_123456789",
            "api_key": "xi_synthetic_key_value_not_real_123456",
        },
    }


def _client(store: InMemoryProviderWebhookEventStore) -> TestClient:
    app = FastAPI()
    app.state.runtime_config = {
        "APP_ENV": "staging",
        "DIALER_WEBHOOK_STAGING_SYNTHETIC_ENABLED": "true",
        "DIALER_WEBHOOK_PUBLIC_ENABLED": "true",
        "DIALER_WEBHOOK_REAL_PROVIDER_ENABLED": "true",
        "WEBHOOK_METADATA_ONLY_MODE": "true",
        "TRANSCRIPT_QA_ENABLED": "false",
        "AUDIO_CAPTURE_ENABLED": "false",
        "RAW_PAYLOAD_PERSISTENCE": "false",
        "DIALER_PROVIDER_EGRESS_ENABLED": "false",
        "DIALER_LIVE_DISPATCH_ENABLED": "false",
        "ELEVENLABS_WEBHOOK_SECRET": SIGNING_MATERIAL,
    }
    app.include_router(router)
    set_provider_webhook_event_store_for_tests(store)
    return TestClient(app)


def _assert(condition: bool, reason: str) -> None:
    if not condition:
        raise AssertionError(reason)


def main() -> int:
    reset_private_post_call_webhook_state_for_tests()
    store = InMemoryProviderWebhookEventStore()
    client = _client(store)
    payload = _payload()

    first = client.post(
        "/internal/hyperion/webhooks/elevenlabs/post-call",
        content=_body(payload),
        headers=_headers(payload),
    )
    _assert(first.status_code == 200, "valid synthetic provider event rejected")
    first_body = first.json()
    _assert(first_body["durable_event"]["persisted"], "durable event not persisted")
    _assert(
        first_body["durable_event"]["event_type"] == "call_initiation_failure",
        "event type not retained",
    )

    replay = client.post(
        "/internal/hyperion/webhooks/elevenlabs/post-call",
        content=_body(payload),
        headers=_headers(payload),
    )
    _assert(replay.status_code == 200, "same payload replay rejected")
    _assert(replay.json()["status"] == "replayed", "same payload did not replay")

    changed = dict(payload)
    changed["failure_reason"] = "different_synthetic_failure"
    conflict = client.post(
        "/internal/hyperion/webhooks/elevenlabs/post-call",
        content=_body(changed),
        headers=_headers(changed),
    )
    _assert(conflict.status_code == 409, "idempotency conflict not rejected")

    record = store.records()[0]
    serialized = json.dumps(record.sanitized_metadata)
    _assert("Synthetic provider transcript" not in serialized, "transcript leaked")
    _assert("SYNTHETIC_PHONE_REFERENCE" not in serialized, "phone reference leaked")
    _assert("agent_TEST_PROVIDER_REFERENCE" not in serialized, "provider ID leaked")
    _assert(store.audit_records(), "audit record was not created")

    print("PROVIDER_WEBHOOK_DURABLE_EVENT_REHEARSAL_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
