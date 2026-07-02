from __future__ import annotations

import json
from pathlib import Path

from core.domain.post_call import (
    SyntheticPostCallWebhookProcessor,
    build_synthetic_webhook_signature,
    canonical_body,
    verify_synthetic_webhook_signature,
)


FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "webhook"
SIGNING_MATERIAL = "<TEST_ONLY_WEBHOOK_SIGNING_MATERIAL>"
NOW = 1_782_770_000


def _fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def _signed(payload: dict, *, timestamp: int = NOW) -> str:
    return build_synthetic_webhook_signature(
        canonical_body(payload),
        signing_material=SIGNING_MATERIAL,
        timestamp=timestamp,
    )


def test_signature_validation_accepts_valid_synthetic_header() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    result = verify_synthetic_webhook_signature(
        canonical_body(payload),
        _signed(payload),
        signing_material=SIGNING_MATERIAL,
        now=NOW,
    )

    assert result.accepted is True
    assert result.reason == "signature_valid"


def test_signature_validation_rejects_missing_invalid_and_stale_headers() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    body = canonical_body(payload)

    missing = verify_synthetic_webhook_signature(
        body,
        None,
        signing_material=SIGNING_MATERIAL,
        now=NOW,
    )
    invalid = verify_synthetic_webhook_signature(
        body,
        f"t={NOW},v0=bad",
        signing_material=SIGNING_MATERIAL,
        now=NOW,
    )
    stale = verify_synthetic_webhook_signature(
        body,
        _signed(payload, timestamp=NOW - 301),
        signing_material=SIGNING_MATERIAL,
        now=NOW,
    )

    assert missing.reason == "missing_signature"
    assert invalid.reason == "invalid_signature"
    assert stale.reason == "stale_signature"


def test_processor_accepts_valid_synthetic_event_once() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    processor = SyntheticPostCallWebhookProcessor(signing_material=SIGNING_MATERIAL)

    result = processor.process(payload, signature_header=_signed(payload), now=NOW)

    assert result.accepted is True
    assert result.reason == "accepted"
    assert result.sanitized is not None
    assert result.sanitized["allowed_metadata"]["status"] == "completed"
    assert result.sanitized["allowed_metadata"]["event_type"] == "post_call_completed"
    assert result.sanitized["allowed_metadata"]["event_id_hash"]
    assert result.sanitized["webhook_policy"]["public_webhook_exposed"] is False


def test_processor_replays_same_idempotency_key_and_same_payload() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    processor = SyntheticPostCallWebhookProcessor(signing_material=SIGNING_MATERIAL)

    first = processor.process(payload, signature_header=_signed(payload), now=NOW)
    replay = processor.process(payload, signature_header=_signed(payload), now=NOW)

    assert first.accepted is True
    assert replay.accepted is True
    assert replay.replayed is True
    assert replay.reason == "idempotency_replay"
    assert replay.sanitized == first.sanitized


def test_processor_conflicts_same_idempotency_key_different_payload() -> None:
    payload = _fixture("valid_call_completed.synthetic.json")
    changed = dict(payload)
    changed["status"] = "failed"
    processor = SyntheticPostCallWebhookProcessor(signing_material=SIGNING_MATERIAL)

    first = processor.process(payload, signature_header=_signed(payload), now=NOW)
    conflict = processor.process(changed, signature_header=_signed(changed), now=NOW)

    assert first.accepted is True
    assert conflict.accepted is False
    assert conflict.conflict is True
    assert conflict.reason == "idempotency_conflict"


def test_processor_rejects_replayed_event_id_with_new_idempotency_key() -> None:
    payload = _fixture("replay_event.synthetic.json")
    replayed = dict(payload)
    replayed["idempotency_key"] = "webhook-rehearsal-replay-002"
    processor = SyntheticPostCallWebhookProcessor(signing_material=SIGNING_MATERIAL)

    first = processor.process(payload, signature_header=_signed(payload), now=NOW)
    second = processor.process(replayed, signature_header=_signed(replayed), now=NOW)

    assert first.accepted is True
    assert second.accepted is False
    assert second.reason == "replayed_event_id"


def test_processor_rejects_missing_idempotency_key() -> None:
    payload = _fixture("missing_idempotency.synthetic.json")
    processor = SyntheticPostCallWebhookProcessor(signing_material=SIGNING_MATERIAL)

    result = processor.process(payload, signature_header=_signed(payload), now=NOW)

    assert result.accepted is False
    assert result.reason == "missing_idempotency_key"


def test_processor_rejects_invalid_signature() -> None:
    payload = _fixture("invalid_signature.synthetic.json")
    processor = SyntheticPostCallWebhookProcessor(signing_material=SIGNING_MATERIAL)

    result = processor.process(payload, signature_header=f"t={NOW},v0=bad", now=NOW)

    assert result.accepted is False
    assert result.reason == "invalid_signature"
