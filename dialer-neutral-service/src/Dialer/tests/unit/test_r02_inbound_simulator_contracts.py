from __future__ import annotations

from core.domain.inbound_r02 import (
    HandoffTargetResolver,
    InboundRoutingPolicy,
    R02InboundEventContract,
    R02InboundSimulator,
    RuntimeInvariant,
    TwilioInboundAdapter,
    build_platform_inbound_contract,
    build_synthetic_twilio_inbound_payload,
)
from core.domain.post_call import build_synthetic_webhook_signature, canonical_body


SIGNING_MATERIAL = "<TEST_ONLY_R02_INBOUND_SIGNING_MATERIAL>"
NOW = 1_782_900_000


def _signed(payload: dict) -> str:
    return build_synthetic_webhook_signature(
        canonical_body(payload),
        signing_material=SIGNING_MATERIAL,
        timestamp=NOW,
    )


def test_platform_inbound_contract_contains_only_sanitized_refs() -> None:
    payload = build_synthetic_twilio_inbound_payload()
    policy = InboundRoutingPolicy(signing_material=SIGNING_MATERIAL)
    result = policy.process(
        payload,
        adapter=TwilioInboundAdapter(),
        signature_header=_signed(payload),
        now=NOW,
    )

    assert result.event is not None
    contract = build_platform_inbound_contract("cedco-r02", result.event)
    assert isinstance(contract, R02InboundEventContract)
    assert contract.route_decision == "inbound_to_ai"
    assert contract.caller_ref_present is True
    assert contract.provider_ref_present is True
    assert contract.provider_egress_enabled is False
    assert contract.live_calls_enabled is False
    assert "[PHONE_REDACTED]" not in str(contract)


def test_inbound_simulator_runs_twilio_and_pbx_without_real_connections() -> None:
    simulator = R02InboundSimulator(signing_material=SIGNING_MATERIAL, now=NOW)
    twilio = simulator.run_twilio()
    pbx = simulator.run_pbx()

    assert twilio["accepted"] is True
    assert twilio["route_decision"] == "inbound_to_ai"
    assert twilio["appointment_intent"].appointment_requested is True
    assert twilio["outbound_call_called"] is False
    assert twilio["provider_egress_enabled"] is False
    assert pbx["accepted"] is True
    assert pbx["route_decision"] == "inbound_to_pbx"
    assert pbx["handoff_decision"].route_decision == "pbx"


def test_runtime_invariants_block_outbound_or_egress_modes() -> None:
    simulator = R02InboundSimulator(
        signing_material=SIGNING_MATERIAL,
        now=NOW,
        runtime=RuntimeInvariant(provider_egress_enabled=True),
    )

    result = simulator.run_twilio()

    assert result["accepted"] is False
    assert result["reason"] == "provider_egress_must_remain_disabled"


def test_handoff_target_resolver_uses_sanitized_refs() -> None:
    resolver = HandoffTargetResolver()

    human = resolver.resolve("inbound_to_human")
    pbx = resolver.resolve("inbound_to_pbx")

    assert human.target_ref == "human-queue-r02"
    assert pbx.target_ref == "pbx-route-r02"
    assert human.transfer_to_number_enabled is False
    assert pbx.transfer_to_number_enabled is False
