#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "Dialer"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from core.domain.post_call import (  # noqa: E402
    SyntheticPostCallWebhookProcessor,
    build_synthetic_webhook_signature,
    canonical_body,
)


FIXTURE_DIR = ROOT / "src" / "Dialer" / "tests" / "fixtures" / "webhook"
SIGNING_MATERIAL = "<TEST_ONLY_WEBHOOK_SIGNING_MATERIAL>"
NOW = 1_782_770_000


def _fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def _signed(payload: dict) -> str:
    return build_synthetic_webhook_signature(
        canonical_body(payload),
        signing_material=SIGNING_MATERIAL,
        timestamp=NOW,
    )


def _assert(condition: bool, reason: str) -> None:
    if not condition:
        raise AssertionError(reason)


def main() -> int:
    processor = SyntheticPostCallWebhookProcessor(signing_material=SIGNING_MATERIAL)

    completed = _fixture("valid_call_completed.synthetic.json")
    accepted = processor.process(completed, signature_header=_signed(completed), now=NOW)
    _assert(accepted.accepted and accepted.reason == "accepted", "valid event rejected")
    _assert(accepted.sanitized is not None, "valid event had no sanitized output")

    replay = processor.process(completed, signature_header=_signed(completed), now=NOW)
    _assert(replay.accepted and replay.replayed, "same idempotency replay failed")

    changed = dict(completed)
    changed["status"] = "failed"
    conflict = processor.process(changed, signature_header=_signed(changed), now=NOW)
    _assert(conflict.conflict, "idempotency conflict was not detected")

    replay_payload = _fixture("replay_event.synthetic.json")
    replay_first = processor.process(
        replay_payload,
        signature_header=_signed(replay_payload),
        now=NOW,
    )
    _assert(replay_first.accepted, "replay fixture first claim failed")
    replay_second_payload = dict(replay_payload)
    replay_second_payload["idempotency_key"] = "webhook-rehearsal-replay-002"
    replay_second = processor.process(
        replay_second_payload,
        signature_header=_signed(replay_second_payload),
        now=NOW,
    )
    _assert(replay_second.reason == "replayed_event_id", "event replay not blocked")

    invalid = _fixture("invalid_signature.synthetic.json")
    bad_signature = processor.process(
        invalid,
        signature_header=f"t={NOW},v0=bad",
        now=NOW,
    )
    _assert(bad_signature.reason == "invalid_signature", "invalid signature accepted")

    missing_idempotency = _fixture("missing_idempotency.synthetic.json")
    missing = processor.process(
        missing_idempotency,
        signature_header=_signed(missing_idempotency),
        now=NOW,
    )
    _assert(missing.reason == "missing_idempotency_key", "missing idempotency accepted")

    content = _fixture("with_transcript_audio_pii.synthetic.json")
    content_result = processor.process(content, signature_header=_signed(content), now=NOW)
    _assert(content_result.accepted, "content fixture rejected")
    sanitized = content_result.sanitized or {}
    blocked_content = set(sanitized.get("blocked_content", []))
    blocked_sensitive = set(sanitized.get("blocked_sensitive", []))
    _assert(
        {"transcript", "audio_url", "audio", "summary", "analysis", "raw_payload"}.issubset(
            blocked_content
        ),
        "content fields were not blocked",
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
        "sensitive fields were not blocked",
    )

    print("POST_CALL_WEBHOOK_REHEARSAL_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
