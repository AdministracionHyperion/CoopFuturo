from __future__ import annotations

import pytest

from core.domain.notifications import (
    WhatsAppMessageValidationError,
    prepare_whatsapp_text_message,
)
from core.domain.providers.whatsapp_readiness import (
    build_whatsapp_provider_readiness,
)


def test_prepare_whatsapp_text_message_hashes_recipient() -> None:
    prepared = prepare_whatsapp_text_message(
        to_number="573000000000",
        text="Resumen de prueba",
    )

    assert prepared.to_number == "573000000000"
    assert prepared.recipient_ref.startswith("phone_sha256:")
    assert "573000000000" not in prepared.recipient_ref
    assert prepared.message_length == len("Resumen de prueba")


def test_prepare_whatsapp_text_message_rejects_invalid_values() -> None:
    with pytest.raises(WhatsAppMessageValidationError, match="invalid_whatsapp_recipient"):
        prepare_whatsapp_text_message(to_number="not-a-phone", text="Hola")

    with pytest.raises(WhatsAppMessageValidationError, match="message_text_required"):
        prepare_whatsapp_text_message(to_number="573000000000", text=" ")


def test_whatsapp_readiness_defaults_block_live_send() -> None:
    readiness = build_whatsapp_provider_readiness({})

    assert readiness.dry_run_ready is True
    assert readiness.live_ready is False
    assert "provider_mode_disabled" in readiness.blockers
    assert "provider_egress_disabled" in readiness.blockers
    assert readiness.to_safe_dict()["access_token_present"] is False


def test_whatsapp_readiness_allows_live_when_explicitly_configured() -> None:
    readiness = build_whatsapp_provider_readiness(
        {
            "WHATSAPP_PROVIDER_MODE": "sandbox_candidate",
            "WHATSAPP_PROVIDER_EGRESS_ENABLED": "true",
            "WHATSAPP_SEND_ENABLED": "true",
            "WHATSAPP_GRAPH_API_URL": "https://graph.example.test/v1",
            "WHATSAPP_PHONE_NUMBER_ID": "safe-phone-number-id",
            "WHATSAPP_ACCESS_TOKEN": "test-token-not-real",
        }
    )

    assert readiness.live_ready is True
    assert readiness.blockers == []
    safe = readiness.to_safe_dict()
    assert safe["access_token_present"] is True
    assert "test-token-not-real" not in str(safe)
