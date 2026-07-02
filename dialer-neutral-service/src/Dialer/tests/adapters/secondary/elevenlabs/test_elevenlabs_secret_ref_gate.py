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
from tests.fixtures.synthetic_provider_refs import (
    SAFE_PROVIDER_REF_CONFIG,
    synthetic_test_resolver,
)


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


def _safe_config() -> dict[str, str]:
    return dict(SAFE_PROVIDER_REF_CONFIG)


async def _attempt(gate: ElevenLabsProviderGate) -> None:
    await gate.initiate_call("safe-ref", "safe-number-ref", "[PHONE_REDACTED]")


@pytest.mark.asyncio
async def test_egress_false_blocks_provider_even_with_resolver() -> None:
    fake = _FakeProvider()
    readiness = build_elevenlabs_provider_readiness(
        _safe_config(),
        resolver=synthetic_test_resolver(),
    )
    gate = ElevenLabsProviderGate(fake, readiness)

    with pytest.raises(ElevenLabsProviderGateError):
        await _attempt(gate)

    assert fake.call_count == 0
    assert "provider_egress_disabled" in provider_invocation_blockers(readiness)


@pytest.mark.asyncio
async def test_resolver_disabled_blocks_provider() -> None:
    fake = _FakeProvider()
    readiness = build_elevenlabs_provider_readiness(_safe_config())
    gate = ElevenLabsProviderGate(fake, readiness)

    with pytest.raises(ElevenLabsProviderGateError):
        await _attempt(gate)

    assert fake.call_count == 0
    assert "secret_ref_resolver_disabled" in provider_invocation_blockers(readiness)


@pytest.mark.asyncio
async def test_missing_refs_block_provider() -> None:
    fake = _FakeProvider()
    readiness = build_elevenlabs_provider_readiness(
        {"ELEVENLABS_PROVIDER_MODE": "sandbox_candidate"}
    )
    gate = ElevenLabsProviderGate(fake, readiness)

    with pytest.raises(ElevenLabsProviderGateError):
        await _attempt(gate)

    assert fake.call_count == 0
    assert "missing_elevenlabs_api_key_ref" in provider_invocation_blockers(readiness)


@pytest.mark.asyncio
async def test_live_calls_false_blocks_provider() -> None:
    fake = _FakeProvider()
    readiness = build_elevenlabs_provider_readiness(
        _safe_config(),
        resolver=synthetic_test_resolver(),
    )
    gate = ElevenLabsProviderGate(fake, readiness)

    with pytest.raises(ElevenLabsProviderGateError):
        await _attempt(gate)

    assert fake.call_count == 0
    assert "live_calls_disabled" in provider_invocation_blockers(readiness)


@pytest.mark.asyncio
async def test_no_provider_network_call() -> None:
    fake = _FakeProvider()
    readiness = build_elevenlabs_provider_readiness(_safe_config())
    gate = ElevenLabsProviderGate(fake, readiness)

    with pytest.raises(ElevenLabsProviderGateError):
        await gate.get_agents()

    assert fake.call_count == 0
    assert fake.network_used is False


def test_fake_provider_only_used_in_tests() -> None:
    assert _FakeProvider.__module__.endswith("test_elevenlabs_secret_ref_gate")
