from __future__ import annotations

from typing import Any, Optional

import pytest

from adapters.secondary.elevenlabs.elevenlabs_provider_gate import (
    ElevenLabsProviderGate,
    ElevenLabsProviderGateError,
    provider_invocation_blockers,
)
from core.domain.providers.elevenlabs_readiness import (
    build_elevenlabs_provider_readiness,
)
from core.ports.outbound.i_call_provider import CallResult


class _FakeProvider:
    def __init__(self) -> None:
        self.call_count = 0
        self.network_used = False

    async def initiate_call(
        self,
        agent_id: str,
        phone_number_id: str,
        to_number: str,
        variables: Optional[dict[str, Any]] = None,
        custom_message: Optional[str] = None,
    ) -> CallResult:
        self.call_count += 1
        self.network_used = True
        return CallResult(success=True, conversation_id="fake-conversation")

    async def get_agents(self) -> list[Any]:
        self.call_count += 1
        self.network_used = True
        return []

    async def get_phone_numbers(self) -> list[Any]:
        self.call_count += 1
        self.network_used = True
        return []

    async def import_phone_number(
        self,
        phone_number: str,
        label: str,
        outbound_trunk_config: Optional[dict] = None,
        inbound_trunk_config: Optional[dict] = None,
    ) -> Any:
        self.call_count += 1
        self.network_used = True
        return {}

    async def get_conversation_data(self, conversation_id: str) -> dict[str, Any]:
        self.call_count += 1
        self.network_used = True
        return {}


def _safe_sandbox_config() -> dict[str, str]:
    return {
        "ELEVENLABS_PROVIDER_MODE": "sandbox_candidate",
        "ELEVENLABS_PROVIDER_EGRESS_ENABLED": "false",
        "ELEVENLABS_LIVE_CALLS_ENABLED": "false",
        "ELEVENLABS_API_KEY_REF": "<SECRET_MANAGER_REF_ELEVENLABS_API_KEY>",
        "ELEVENLABS_AGENT_REF": "<SECRET_MANAGER_REF_ELEVENLABS_AGENT>",
        "ELEVENLABS_PHONE_NUMBER_REF": "<SECRET_MANAGER_REF_ELEVENLABS_PHONE_NUMBER>",
        "ELEVENLABS_WEBHOOK_SECRET_REF": "<SECRET_MANAGER_REF_ELEVENLABS_WEBHOOK_SECRET>",
        "SIP_TRUNK_REF": "<SECRET_MANAGER_REF_SIP_TRUNK>",
    }


async def _attempt(gate: ElevenLabsProviderGate) -> None:
    await gate.initiate_call(
        agent_id="safe-ref",
        phone_number_id="safe-phone-ref",
        to_number="[PHONE_REDACTED]",
    )


@pytest.mark.asyncio
async def test_provider_not_invoked_when_egress_false() -> None:
    fake = _FakeProvider()
    readiness = build_elevenlabs_provider_readiness(_safe_sandbox_config())
    gate = ElevenLabsProviderGate(fake, readiness)

    with pytest.raises(ElevenLabsProviderGateError):
        await _attempt(gate)

    assert fake.call_count == 0
    assert fake.network_used is False
    assert "provider_egress_disabled" in provider_invocation_blockers(readiness)


@pytest.mark.asyncio
async def test_provider_not_invoked_when_mode_disabled() -> None:
    fake = _FakeProvider()
    readiness = build_elevenlabs_provider_readiness({})
    gate = ElevenLabsProviderGate(fake, readiness)

    with pytest.raises(ElevenLabsProviderGateError):
        await _attempt(gate)

    assert fake.call_count == 0
    assert "provider_mode_disabled" in provider_invocation_blockers(readiness)


@pytest.mark.asyncio
async def test_provider_not_invoked_when_refs_missing() -> None:
    fake = _FakeProvider()
    readiness = build_elevenlabs_provider_readiness(
        {"ELEVENLABS_PROVIDER_MODE": "sandbox_candidate"}
    )
    gate = ElevenLabsProviderGate(fake, readiness)

    with pytest.raises(ElevenLabsProviderGateError):
        await _attempt(gate)

    assert fake.call_count == 0
    blockers = provider_invocation_blockers(readiness)
    assert "missing_elevenlabs_api_key_ref" in blockers
    assert "missing_elevenlabs_agent_ref" in blockers
    assert "missing_elevenlabs_phone_number_ref" in blockers


@pytest.mark.asyncio
async def test_provider_not_invoked_when_live_calls_false() -> None:
    fake = _FakeProvider()
    readiness = build_elevenlabs_provider_readiness(_safe_sandbox_config())
    gate = ElevenLabsProviderGate(fake, readiness)

    with pytest.raises(ElevenLabsProviderGateError):
        await _attempt(gate)

    assert fake.call_count == 0
    assert "live_calls_disabled" in provider_invocation_blockers(readiness)


def test_fake_provider_is_test_local_only() -> None:
    assert _FakeProvider.__module__.endswith("test_elevenlabs_provider_gate")


@pytest.mark.asyncio
async def test_no_network_call_for_catalog_methods_when_blocked() -> None:
    fake = _FakeProvider()
    gate = ElevenLabsProviderGate(fake, build_elevenlabs_provider_readiness({}))

    with pytest.raises(ElevenLabsProviderGateError):
        await gate.get_agents()
    with pytest.raises(ElevenLabsProviderGateError):
        await gate.get_phone_numbers()

    assert fake.call_count == 0
    assert fake.network_used is False
