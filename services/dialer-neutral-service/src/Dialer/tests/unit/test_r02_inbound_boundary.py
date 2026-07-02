from __future__ import annotations

from core.domain.inbound_r02 import (
    HumanHandoffPolicy,
    InboundRoutingPolicy,
    PbxInboundAdapter,
    TransferToNumberPolicy,
    TwilioInboundAdapter,
    build_synthetic_pbx_inbound_payload,
    build_synthetic_twilio_inbound_payload,
)
from core.domain.post_call import build_synthetic_webhook_signature, canonical_body


SIGNING_MATERIAL = "<TEST_ONLY_R02_INBOUND_SIGNING_MATERIAL>"
NOW = 1_782_900_000


def _signed(payload: dict, *, timestamp: int = NOW) -> str:
    return build_synthetic_webhook_signature(
        canonical_body(payload),
        signing_material=SIGNING_MATERIAL,
        timestamp=timestamp,
    )


def test_synthetic_twilio_inbound_payload_accepted_and_sanitized() -> None:
    payload = build_synthetic_twilio_inbound_payload()
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    result = policy.process(
        payload,
        adapter=TwilioInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )

    assert result.accepted is True
    assert result.reason == "accepted"
    assert result.event is not None
    assert result.event.decision == "inbound_to_ai"
    assert result.event.caller_ref.startswith("phone_sha256:")
    assert "[PHONE_REDACTED]" not in str(result.event)
    assert result.event.metadata["provider_egress_enabled"] is False
    assert result.event.metadata["live_calls_enabled"] is False


def test_invalid_signature_rejected() -> None:
    payload = build_synthetic_twilio_inbound_payload()
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    result = policy.process(
        payload,
        adapter=TwilioInboundAdapter(),
        signature_header=f"t={NOW},v0=bad",
        now=NOW,
    )

    assert result.accepted is False
    assert result.reason == "invalid_signature"


def test_replay_event_rejected_with_new_idempotency_key() -> None:
    payload = build_synthetic_twilio_inbound_payload()
    replayed = dict(payload)
    replayed["idempotency_key"] = "twilio-inbound-replay-new-idempotency"
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    first = policy.process(
        payload,
        adapter=TwilioInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )
    second = policy.process(
        replayed,
        adapter=TwilioInboundAdapter(),
        signature_header=_signed(replayed),
        now=NOW,
    )

    assert first.accepted is True
    assert second.accepted is False
    assert second.reason == "replayed_event_id"


def test_same_idempotency_key_same_payload_replays() -> None:
    payload = build_synthetic_twilio_inbound_payload()
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    first = policy.process(
        payload,
        adapter=TwilioInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )
    replay = policy.process(
        payload,
        adapter=TwilioInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )

    assert first.accepted is True
    assert replay.accepted is True
    assert replay.replayed is True
    assert replay.reason == "idempotency_replay"


def test_same_idempotency_key_different_payload_conflicts() -> None:
    payload = build_synthetic_twilio_inbound_payload()
    changed = dict(payload)
    changed["intent"] = "knowledge"
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    first = policy.process(
        payload,
        adapter=TwilioInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )
    conflict = policy.process(
        changed,
        adapter=TwilioInboundAdapter(),
        signature_header=_signed(changed),
        now=NOW,
    )

    assert first.accepted is True
    assert conflict.accepted is False
    assert conflict.conflict is True
    assert conflict.reason == "idempotency_conflict"


def test_pbx_synthetic_event_routes_to_pbx_or_human_without_real_provider() -> None:
    payload = build_synthetic_pbx_inbound_payload()
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    result = policy.process(
        payload,
        adapter=PbxInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )

    assert result.accepted is True
    assert result.event is not None
    assert result.event.provider == "pbx_synthetic"
    assert result.event.decision == "inbound_to_pbx"
    assert result.event.provider_ref.startswith("provider_ref:")


def test_human_handoff_policy_and_transfer_to_number_remain_safe() -> None:
    handoff = HumanHandoffPolicy(enabled=True, pbx_fallback_enabled=False)
    decision = handoff.decide({"status": "ringing", "handoff_requested": True, "intent": "unknown"})
    transfer_ok, transfer_reason = TransferToNumberPolicy(enabled=False).validate()

    assert decision == "inbound_to_human"
    assert transfer_ok is True
    assert transfer_reason == "transfer_to_number_blocked"
    assert TransferToNumberPolicy(enabled=True).validate()[0] is False
