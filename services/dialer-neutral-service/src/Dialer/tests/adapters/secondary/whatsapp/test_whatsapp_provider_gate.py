from __future__ import annotations

from typing import Any

import pytest

from adapters.secondary.whatsapp import (
    WhatsAppProviderGate,
    WhatsAppProviderGateError,
    provider_invocation_blockers,
)
from core.domain.providers.whatsapp_readiness import (
    build_whatsapp_provider_readiness,
)
from core.ports.outbound.i_whatsapp_notifier import WhatsAppSendResult


class _FakeNotifier:
    def __init__(self) -> None:
        self.call_count = 0
        self.network_used = False

    async def send_text(
        self,
        *,
        to_number: str,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> WhatsAppSendResult:
        self.call_count += 1
        self.network_used = True
        return WhatsAppSendResult(
            success=True,
            provider_message_id="wamid.TEST_SAFE_REFERENCE",
            provider_status_code=200,
            provider_status_class="2xx",
        )


def _ready_config() -> dict[str, str]:
    return {
        "WHATSAPP_PROVIDER_MODE": "sandbox_candidate",
        "WHATSAPP_PROVIDER_EGRESS_ENABLED": "true",
        "WHATSAPP_SEND_ENABLED": "true",
        "WHATSAPP_GRAPH_API_URL": "https://graph.example.test/v1",
        "WHATSAPP_PHONE_NUMBER_ID": "safe-phone-number-id",
        "WHATSAPP_ACCESS_TOKEN": "test-token-not-real",
    }


@pytest.mark.asyncio
async def test_whatsapp_provider_not_invoked_when_blocked() -> None:
    fake = _FakeNotifier()
    readiness = build_whatsapp_provider_readiness({})
    gate = WhatsAppProviderGate(fake, readiness)

    with pytest.raises(WhatsAppProviderGateError):
        await gate.send_text(to_number="573000000000", text="Hola")

    assert fake.call_count == 0
    assert fake.network_used is False
    assert "provider_egress_disabled" in provider_invocation_blockers(readiness)


@pytest.mark.asyncio
async def test_whatsapp_provider_invoked_when_ready() -> None:
    fake = _FakeNotifier()
    gate = WhatsAppProviderGate(fake, build_whatsapp_provider_readiness(_ready_config()))

    result = await gate.send_text(to_number="573000000000", text="Hola")

    assert result.success is True
    assert fake.call_count == 1
    assert fake.network_used is True
