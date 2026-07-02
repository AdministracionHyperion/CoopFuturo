from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from adapters.primary.api.routes.internal_dialer import (
    reset_internal_dialer_idempotency_for_tests,
    router as internal_dialer_router,
)


@pytest.fixture
def client() -> TestClient:
    reset_internal_dialer_idempotency_for_tests()
    app = FastAPI()
    app.include_router(internal_dialer_router)
    return TestClient(app)


def _safe_payload() -> dict:
    return {
        "tenant_id": "coop-futuro",
        "source": "coop-futuro-contact-center",
        "safe_contact_ref": "contact_ref_001",
        "consent": {"granted": True},
        "consent_ref": "consent_ref_001",
        "agent_ref": "alias:main-agent",
        "dynamic_variables": {"first_name": "Cliente"},
        "metadata": {"case_ref": "case_ref_001"},
    }


def test_neutral_dry_run_accepts_safe_payload(client: TestClient) -> None:
    response = client.post(
        "/internal/dialer/calls/dry-run",
        json=_safe_payload(),
        headers={"Idempotency-Key": "dialer-key-010"},
    )

    assert response.status_code == 202, response.text
    assert response.json()["status"] == "dry_run_accepted"
    assert response.json()["would_call_provider"] is False
    assert response.json()["provider_egress"] is False


def test_neutral_dispatch_endpoint_is_blocked(client: TestClient) -> None:
    response = client.post(
        "/internal/dialer/calls/dispatch",
        json=_safe_payload(),
        headers={"Idempotency-Key": "dialer-dispatch-key-001"},
    )

    assert response.status_code == 403
    assert response.json()["status"] == "blocked"
    assert response.json()["provider_egress"] is False


def test_neutral_readiness_reports_safe_defaults(client: TestClient) -> None:
    response = client.get("/internal/dialer/readiness")

    assert response.status_code == 200
    body = response.json()
    assert body["dry_run_ready"] is True
    assert body["dispatch_ready"] is False
    assert body["provider_egress_enabled"] is False
    assert body["live_dispatch_enabled"] is False
