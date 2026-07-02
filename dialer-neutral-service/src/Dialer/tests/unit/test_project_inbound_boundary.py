from __future__ import annotations

from core.domain.inbound_project import (
    HumanHandoffPolicy,
    InboundRoutingPolicy,
    ProjectInboundSimulator,
    TelephonyGatewayInboundAdapter,
    TransferToNumberPolicy,
    VoiceProviderInboundAdapter,
    build_synthetic_gateway_inbound_payload,
    build_synthetic_voice_provider_inbound_payload,
)
from core.domain.post_call import build_synthetic_webhook_signature, canonical_body


SIGNING_MATERIAL = "<TEST_ONLY_PROJECT_INBOUND_SIGNING_MATERIAL>"
NOW = 1_782_900_000


def _signed(payload: dict, *, timestamp: int = NOW) -> str:
    return build_synthetic_webhook_signature(
        canonical_body(payload),
        signing_material=SIGNING_MATERIAL,
        timestamp=timestamp,
    )


def test_synthetic_voice_provider_payload_accepted_and_sanitized() -> None:
    payload = build_synthetic_voice_provider_inbound_payload()
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    result = policy.process(
        payload,
        adapter=VoiceProviderInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )

    assert result.accepted is True
    assert result.reason == "accepted"
    assert result.event is not None
    assert result.event.decision == "route_to_ai"
    assert result.event.caller_ref.startswith("phone_sha256:")
    assert "[PHONE_REDACTED]" not in str(result.event)
    assert result.event.metadata["provider_egress_enabled"] is False
    assert result.event.metadata["live_calls_enabled"] is False


def test_invalid_signature_rejected() -> None:
    payload = build_synthetic_voice_provider_inbound_payload()
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    result = policy.process(
        payload,
        adapter=VoiceProviderInboundAdapter(),
        signature_header=f"t={NOW},v0=bad",
        now=NOW,
    )

    assert result.accepted is False
    assert result.reason == "invalid_signature"


def test_replay_event_rejected_with_new_idempotency_key() -> None:
    payload = build_synthetic_voice_provider_inbound_payload()
    replayed = dict(payload)
    replayed["idempotency_key"] = "voice-inbound-replay-new-idempotency"
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    first = policy.process(
        payload,
        adapter=VoiceProviderInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )
    second = policy.process(
        replayed,
        adapter=VoiceProviderInboundAdapter(),
        signature_header=_signed(replayed),
        now=NOW,
    )

    assert first.accepted is True
    assert second.accepted is False
    assert second.reason == "replayed_event_id"


def test_same_idempotency_key_same_payload_replays() -> None:
    payload = build_synthetic_voice_provider_inbound_payload()
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    first = policy.process(
        payload,
        adapter=VoiceProviderInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )
    replay = policy.process(
        payload,
        adapter=VoiceProviderInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )

    assert first.accepted is True
    assert replay.accepted is True
    assert replay.replayed is True
    assert replay.reason == "idempotency_replay"


def test_gateway_event_routes_to_queue_without_real_provider() -> None:
    payload = build_synthetic_gateway_inbound_payload()
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)

    result = policy.process(
        payload,
        adapter=TelephonyGatewayInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )

    assert result.accepted is True
    assert result.event is not None
    assert result.event.provider == "telephony_gateway_synthetic"
    assert result.event.decision == "route_to_queue"
    assert result.event.provider_ref.startswith("provider_ref:")


def test_human_handoff_policy_and_transfer_to_number_remain_safe() -> None:
    handoff = HumanHandoffPolicy(enabled=True, queue_fallback_enabled=False)
    decision = handoff.decide({"status": "ringing", "handoff_requested": True, "intent": "unknown"})
    transfer_ok, transfer_reason = TransferToNumberPolicy(enabled=False).validate()

    assert decision == "route_to_human"
    assert transfer_ok is True
    assert transfer_reason == "transfer_to_number_blocked"
    assert TransferToNumberPolicy(enabled=True).validate()[0] is False


def test_project_inbound_simulator_uses_project_refs_not_customer_names() -> None:
    simulator = ProjectInboundSimulator(
        tenant_ref="coop-futuro",
        project_ref="coop-futuro-contact-center",
        signing_material=SIGNING_MATERIAL,
        now=NOW,
    )

    result = simulator.run_voice_provider()

    assert result["accepted"] is True
    contract = result["platform_contract"]
    assert contract.tenant_ref == "coop-futuro"
    assert contract.project_ref == "coop-futuro-contact-center"
    assert "cedco" not in str(result).lower()
    assert "r02" not in str(result).lower()
