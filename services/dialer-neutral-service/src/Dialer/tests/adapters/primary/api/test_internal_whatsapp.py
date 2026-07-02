from __future__ import annotations

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from adapters.primary.api.routes.internal_whatsapp import (
    reset_internal_whatsapp_state_for_tests,
    router as internal_whatsapp_router,
    set_whatsapp_dependencies,
)
from core.domain.providers.whatsapp_readiness import (
    build_whatsapp_provider_readiness,
)
from core.ports.outbound.i_whatsapp_notifier import WhatsAppSendResult


class _FakeNotifier:
    def __init__(self) -> None:
        self.call_count = 0
        self.last_to_number: str | None = None
        self.last_text: str | None = None

    async def send_text(
        self,
        *,
        to_number: str,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> WhatsAppSendResult:
        self.call_count += 1
        self.last_to_number = to_number
        self.last_text = text
        return WhatsAppSendResult(
            success=True,
            provider_message_id="wamid.TEST_SAFE_REFERENCE",
            provider_status_code=200,
            provider_status_class="2xx",
        )


@pytest.fixture
def client() -> TestClient:
    reset_internal_whatsapp_state_for_tests()
    app = FastAPI()
    app.include_router(internal_whatsapp_router)
    return TestClient(app)


def setup_function() -> None:
    reset_internal_whatsapp_state_for_tests()


def _payload() -> dict[str, Any]:
    return {
        "tenant_id": "coop-futuro",
        "source": "post-call-summary",
        "safe_contact_ref": "contact_ref_001",
        "to_number": "573000000000",
        "text": "Resumen de prueba para CoopFuturo.",
        "consent": {"granted": True},
        "consent_ref": "consent_ref_001",
        "metadata": {"case_ref": "case_ref_001"},
    }


def _ready_config() -> dict[str, str]:
    return {
        "WHATSAPP_PROVIDER_MODE": "sandbox_candidate",
        "WHATSAPP_PROVIDER_EGRESS_ENABLED": "true",
        "WHATSAPP_SEND_ENABLED": "true",
        "WHATSAPP_GRAPH_API_URL": "https://graph.example.test/v1",
        "WHATSAPP_PHONE_NUMBER_ID": "safe-phone-number-id",
        "WHATSAPP_ACCESS_TOKEN": "test-token-not-real",
    }


def test_whatsapp_readiness_reports_safe_defaults(client: TestClient) -> None:
    response = client.get("/internal/dialer/whatsapp/readiness")

    assert response.status_code == 200
    body = response.json()
    assert body["dry_run_ready"] is True
    assert body["live_ready"] is False
    assert body["access_token_present"] is False
    assert "provider_egress_disabled" in body["blockers"]


def test_whatsapp_dry_run_accepts_safe_payload(client: TestClient) -> None:
    response = client.post(
        "/internal/dialer/whatsapp/messages/dry-run",
        json=_payload(),
        headers={"Idempotency-Key": "whatsapp-key-001"},
    )

    assert response.status_code == 202, response.text
    body = response.json()
    assert body["status"] == "dry_run_accepted"
    assert body["provider_egress"] is False
    assert body["would_send_provider"] is False
    assert body["recipient_ref"].startswith("phone_sha256:")
    assert "573000000000" not in str(body)


def test_whatsapp_dry_run_replays_same_payload(client: TestClient) -> None:
    first = client.post(
        "/internal/dialer/whatsapp/messages/dry-run",
        json=_payload(),
        headers={"Idempotency-Key": "whatsapp-key-002"},
    )
    second = client.post(
        "/internal/dialer/whatsapp/messages/dry-run",
        json=_payload(),
        headers={"Idempotency-Key": "whatsapp-key-002"},
    )

    assert first.status_code == 202
    assert second.status_code == 202
    assert second.json()["status"] == "dry_run_accepted"


def test_whatsapp_send_is_blocked_by_default(client: TestClient) -> None:
    response = client.post(
        "/internal/dialer/whatsapp/messages/send",
        json=_payload(),
        headers={"Idempotency-Key": "whatsapp-send-key-001"},
    )

    assert response.status_code == 403
    body = response.json()
    assert body["status"] == "blocked"
    assert body["provider_egress"] is False
    assert body["would_send_provider"] is False


def test_whatsapp_send_uses_notifier_when_ready(client: TestClient) -> None:
    fake = _FakeNotifier()
    set_whatsapp_dependencies(
        fake,
        build_whatsapp_provider_readiness(_ready_config()),
    )

    response = client.post(
        "/internal/dialer/whatsapp/messages/send",
        json=_payload(),
        headers={"Idempotency-Key": "whatsapp-send-key-002"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "sent"
    assert body["provider_egress"] is True
    assert body["would_send_provider"] is True
    assert body["provider_status_class"] == "2xx"
    assert fake.call_count == 1
    assert fake.last_to_number == "573000000000"


def test_whatsapp_send_replay_does_not_invoke_notifier_twice(client: TestClient) -> None:
    fake = _FakeNotifier()
    set_whatsapp_dependencies(
        fake,
        build_whatsapp_provider_readiness(_ready_config()),
    )

    first = client.post(
        "/internal/dialer/whatsapp/messages/send",
        json=_payload(),
        headers={"Idempotency-Key": "whatsapp-send-key-003"},
    )
    second = client.post(
        "/internal/dialer/whatsapp/messages/send",
        json=_payload(),
        headers={"Idempotency-Key": "whatsapp-send-key-003"},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["status"] == "replayed"
    assert fake.call_count == 1
