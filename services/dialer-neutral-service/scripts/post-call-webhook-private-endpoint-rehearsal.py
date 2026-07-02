#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "Dialer"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from adapters.primary.api.routes.internal_post_call_webhooks import (  # noqa: E402
    reset_private_post_call_webhook_state_for_tests,
    router as private_webhooks_router,
)
from core.domain.post_call import build_synthetic_webhook_signature  # noqa: E402


FIXTURE_DIR = ROOT / "src" / "Dialer" / "tests" / "fixtures" / "webhook"
SIGNING_MATERIAL = "<TEST_ONLY_PRIVATE_WEBHOOK_SIGNING_MATERIAL>"


def _fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def _body(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _client() -> TestClient:
    app = FastAPI()
    app.state.runtime_config = {
        "APP_ENV": "staging",
        "DIALER_WEBHOOK_STAGING_SYNTHETIC_ENABLED": "true",
        "DIALER_WEBHOOK_PUBLIC_ENABLED": "false",
        "DIALER_WEBHOOK_TEST_ONLY_SIGNING_MATERIAL": SIGNING_MATERIAL,
    }
    app.include_router(private_webhooks_router)
    return TestClient(app)


def _headers(
    payload: dict[str, Any],
    *,
    timestamp: int | None = None,
    signature: str | None = None,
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
    return {
        "X-Hyperion-Webhook-Timestamp": ts,
        "X-Hyperion-Webhook-Signature": digest,
        "X-Hyperion-Webhook-Event-Id": str(payload["event_id"]),
        "Idempotency-Key": str(payload["idempotency_key"]),
    }


def _post(client: TestClient, payload: dict[str, Any], headers: dict[str, str]):
    return client.post(
        "/internal/hyperion/webhooks/elevenlabs/post-call",
        content=_body(payload),
        headers=headers,
    )


def _assert(condition: bool, reason: str) -> None:
    if not condition:
        raise AssertionError(reason)


def main() -> int:
    reset_private_post_call_webhook_state_for_tests()
    client = _client()

    completed = _fixture("valid_call_completed.synthetic.json")
    accepted = _post(client, completed, _headers(completed))
    _assert(accepted.status_code == 202, "valid signed event rejected")
    accepted_body = accepted.json()
    _assert(accepted_body["provider_egress"] is False, "provider egress not false")
    _assert(accepted_body["live_calls"] is False, "live calls not false")
    _assert(accepted_body["public_webhook"] is False, "public webhook not false")

    replay = _post(client, completed, _headers(completed))
    _assert(replay.status_code == 200, "same idempotency replay failed")
    _assert(replay.json()["status"] == "replayed", "replay status missing")

    changed = dict(completed)
    changed["status"] = "failed"
    conflict = _post(client, changed, _headers(changed))
    _assert(conflict.status_code == 409, "idempotency conflict not detected")

    replay_payload = _fixture("replay_event.synthetic.json")
    replay_first = _post(client, replay_payload, _headers(replay_payload))
    _assert(replay_first.status_code == 202, "replay fixture first post failed")
    replay_second_payload = dict(replay_payload)
    replay_second_payload["idempotency_key"] = "webhook-private-replay-002"
    replay_second = _post(
        client,
        replay_second_payload,
        _headers(replay_second_payload),
    )
    _assert(replay_second.status_code == 409, "event replay was not rejected")
    _assert(
        replay_second.json()["detail"] == "replayed_event_id",
        "event replay reason mismatch",
    )

    invalid = _fixture("valid_call_failed.synthetic.json")
    invalid_headers = _headers(invalid)
    invalid_headers["X-Hyperion-Webhook-Signature"] = "bad"
    invalid_response = _post(client, invalid, invalid_headers)
    _assert(invalid_response.status_code == 401, "invalid signature accepted")

    stale = _fixture("valid_call_failed.synthetic.json")
    stale["event_id"] = "<TEST_ONLY_STALE_EVENT>"
    stale["idempotency_key"] = "webhook-private-stale-001"
    stale_response = _post(
        client,
        stale,
        _headers(stale, timestamp=int(time.time()) - 1_000),
    )
    _assert(stale_response.status_code == 401, "stale timestamp accepted")

    content = _fixture("with_transcript_audio_pii.synthetic.json")
    content_response = _post(client, content, _headers(content))
    _assert(content_response.status_code == 202, "content fixture rejected")
    sanitized = content_response.json()["sanitized"]
    blocked_content = set(sanitized.get("blocked_content", []))
    blocked_sensitive = set(sanitized.get("blocked_sensitive", []))
    _assert(
        {"transcript", "audio_url", "audio", "summary", "analysis", "raw_payload"}.issubset(
            blocked_content
        ),
        "content fields were not stripped",
    )
    _assert(
        {
            "to_number",
            "from_number",
            "ddi",
            "agent_id",
            "phone_number_id",
            "provider_id",
            "api_key",
            "sip_password",
        }.issubset(blocked_sensitive),
        "sensitive fields were not stripped",
    )

    print("POST_CALL_WEBHOOK_PRIVATE_ENDPOINT_REHEARSAL_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
