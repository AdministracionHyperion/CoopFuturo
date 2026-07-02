from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from adapters.primary.api.routes.internal_hyperion import (
    close_internal_hyperion_idempotency_store,
    configure_internal_hyperion_idempotency_store,
    reset_dry_run_idempotency_for_tests,
    router as internal_router,
)


class _ProviderMustNotBeCalled:
    def __init__(self) -> None:
        self.called = False

    async def initiate_call(self, *args, **kwargs):  # pragma: no cover
        self.called = True
        raise AssertionError("provider must not be called")


@pytest.fixture
def client() -> TestClient:
    reset_dry_run_idempotency_for_tests()
    app = FastAPI()
    app.include_router(internal_router)
    return TestClient(app)


def _safe_payload() -> dict:
    return {
        "tenant_id": "tenant_sanitized",
        "source": "hyperion",
        "safe_contact_ref": "contact_ref_001",
        "consent": {"granted": True},
        "consent_ref": "consent_ref_001",
        "agent_ref": "alias:main-agent",
        "dynamic_variables": {"first_name": "Cliente"},
        "metadata": {"case_ref": "case_ref_001"},
    }


def test_dry_run_accepts_safe_payload(client: TestClient) -> None:
    response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=_safe_payload(),
        headers={"Idempotency-Key": "hyperion-key-010"},
    )

    assert response.status_code == 202, response.text
    assert response.json()["status"] == "dry_run_accepted"


def test_dry_run_accepts_body_idempotency_key(client: TestClient) -> None:
    payload = _safe_payload()
    payload["idempotency_key"] = "hyperion-body-key-001"

    response = client.post("/internal/hyperion/calls/dry-run", json=payload)

    assert response.status_code == 202, response.text
    assert response.json()["idempotency_key"] == "hyperion-body-key-001"


def test_dry_run_rejects_header_body_idempotency_mismatch(
    client: TestClient,
) -> None:
    payload = _safe_payload()
    payload["idempotency_key"] = "hyperion-body-key-002"

    response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": "hyperion-header-key-002"},
    )

    assert response.status_code == 400


def test_dry_run_replay_same_request_returns_same_response(
    client: TestClient,
) -> None:
    payload = _safe_payload()
    key = "hyperion-replay-key-001"

    first = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    second = client.post(
        "/internal/hyperion/calls/dry-run",
        json=dict(reversed(list(payload.items()))),
        headers={"Idempotency-Key": key},
    )

    assert first.status_code == 202
    assert second.status_code == 202
    assert second.json() == first.json()
    assert second.json()["provider_egress"] is False
    assert second.json()["would_call_provider"] is False


def test_dry_run_same_key_different_request_conflicts(
    client: TestClient,
) -> None:
    payload = _safe_payload()
    key = "hyperion-conflict-key-001"
    first = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    changed = _safe_payload()
    changed["safe_contact_ref"] = "contact_ref_002"
    second = client.post(
        "/internal/hyperion/calls/dry-run",
        json=changed,
        headers={"Idempotency-Key": key},
    )

    assert first.status_code == 202
    assert second.status_code == 409


def test_dry_run_returns_no_provider_egress(client: TestClient) -> None:
    response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=_safe_payload(),
        headers={"Idempotency-Key": "hyperion-key-011"},
    )
    body = response.json()

    assert body["would_call_provider"] is False
    assert body["provider_egress"] is False
    assert body["blocked_reasons"] == []


def test_dry_run_does_not_use_call_provider(client: TestClient) -> None:
    provider = _ProviderMustNotBeCalled()
    client.app.state.call_provider = provider

    response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=_safe_payload(),
        headers={"Idempotency-Key": "hyperion-key-012"},
    )

    assert response.status_code == 202
    assert provider.called is False


def test_dry_run_replay_does_not_use_call_provider(client: TestClient) -> None:
    provider = _ProviderMustNotBeCalled()
    client.app.state.call_provider = provider
    payload = _safe_payload()
    key = "hyperion-replay-key-002"

    first = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    second = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": key},
    )

    assert first.status_code == 202
    assert second.status_code == 202
    assert provider.called is False


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("phone", "[PHONE_REDACTED]"),
        ("phoneNumber", "[PHONE_REDACTED]"),
        ("to_number", "[PHONE_REDACTED]"),
        ("agent_id", "agent_REDACTEDREAL123456"),
        ("phone_number_id", "phnum_REDACTEDREAL123456"),
        ("rawTranscript", "[REDACTED_TRANSCRIPT]"),
        ("audioUrl", "https://example.invalid/audio/REDACTED"),
        ("rawPayload", {"safe": False}),
        ("token", "redacted-token-placeholder"),
        ("secret", "redacted-secret-placeholder"),
        ("apiKey", "redacted-api-key-placeholder"),
    ],
)
def test_dry_run_rejects_forbidden_fields(
    client: TestClient,
    field: str,
    value: str,
) -> None:
    payload = _safe_payload()
    payload[field] = value

    response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": f"hyperion-key-{field.lower()}"},
    )

    assert response.status_code == 400


def test_dry_run_requires_consent_granted(client: TestClient) -> None:
    payload = _safe_payload()
    payload["consent"] = {"granted": False}

    response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": "hyperion-key-013"},
    )

    assert response.status_code == 400


@pytest.mark.parametrize("field", ["consent_ref", "safe_contact_ref"])
def test_dry_run_requires_contract_fields(client: TestClient, field: str) -> None:
    payload = _safe_payload()
    payload.pop(field)

    response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": f"hyperion-key-missing-{field}"},
    )

    assert response.status_code == 422


def test_dry_run_requires_idempotency_key(client: TestClient) -> None:
    response = client.post("/internal/hyperion/calls/dry-run", json=_safe_payload())

    assert response.status_code == 400


def test_dry_run_rejects_pii_looking_idempotency_key(client: TestClient) -> None:
    response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=_safe_payload(),
        headers={"Idempotency-Key": "phone-1234567890"},
    )

    assert response.status_code == 400


def test_dispatch_endpoint_is_blocked(client: TestClient) -> None:
    response = client.post(
        "/internal/hyperion/calls/dispatch",
        json=_safe_payload(),
        headers={"Idempotency-Key": "hyperion-dispatch-key-001"},
    )

    assert response.status_code == 403
    assert response.json()["status"] == "blocked"
    assert response.json()["reason"] == "live_dispatch_disabled"
    assert response.json()["provider_egress"] is False
    assert response.json()["would_call_provider"] is False


def test_dispatch_blocked_does_not_call_provider(client: TestClient) -> None:
    provider = _ProviderMustNotBeCalled()
    client.app.state.call_provider = provider

    response = client.post(
        "/internal/hyperion/calls/dispatch",
        json=_safe_payload(),
        headers={"Idempotency-Key": "hyperion-dispatch-key-002"},
    )

    assert response.status_code == 403
    assert provider.called is False
    assert response.json()["provider_egress"] is False


def test_dispatch_requires_idempotency_key(client: TestClient) -> None:
    response = client.post("/internal/hyperion/calls/dispatch", json=_safe_payload())

    assert response.status_code == 400


def test_dispatch_replay_same_request_returns_same_blocked_response(
    client: TestClient,
) -> None:
    payload = _safe_payload()
    key = "hyperion-dispatch-key-003"

    first = client.post(
        "/internal/hyperion/calls/dispatch",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    second = client.post(
        "/internal/hyperion/calls/dispatch",
        json=dict(reversed(list(payload.items()))),
        headers={"Idempotency-Key": key},
    )

    assert first.status_code == 403
    assert second.status_code == 403
    assert second.json() == first.json()


def test_dispatch_same_key_different_request_conflicts(client: TestClient) -> None:
    payload = _safe_payload()
    key = "hyperion-dispatch-key-004"
    first = client.post(
        "/internal/hyperion/calls/dispatch",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    changed = _safe_payload()
    changed["safe_contact_ref"] = "contact_ref_002"
    second = client.post(
        "/internal/hyperion/calls/dispatch",
        json=changed,
        headers={"Idempotency-Key": key},
    )

    assert first.status_code == 403
    assert second.status_code == 409


def test_dispatch_rejects_forbidden_payload_before_blocked_response(
    client: TestClient,
) -> None:
    payload = _safe_payload()
    payload["phone"] = "[PHONE_REDACTED]"

    response = client.post(
        "/internal/hyperion/calls/dispatch",
        json=payload,
        headers={"Idempotency-Key": "hyperion-dispatch-key-005"},
    )

    assert response.status_code == 400


def test_internal_readiness_returns_safe_test_response(client: TestClient) -> None:
    client.app.state.runtime_config = {
        "DIALER_RUNTIME_ENV": "test",
        "IDEMPOTENCY_STORE_MODE": "memory",
    }

    response = client.get("/internal/hyperion/readiness")
    body = response.json()

    assert response.status_code == 200
    assert body["dry_run_ready"] is True
    assert body["dispatch_ready"] is False
    assert body["dispatch_blocked_reason"] == ["live_dispatch_disabled"]
    assert body["provider_egress_enabled"] is False
    assert body["live_dispatch_enabled"] is False


def test_internal_readiness_reports_production_memory_blocker(
    client: TestClient,
) -> None:
    client.app.state.runtime_config = {
        "DIALER_RUNTIME_ENV": "production",
        "IDEMPOTENCY_STORE_MODE": "memory",
    }

    response = client.get("/internal/hyperion/readiness")

    assert response.status_code == 200
    assert "production_memory_idempotency_store_not_allowed" in response.json()["blockers"]


def test_internal_readiness_reports_missing_migration_blocker(
    client: TestClient,
) -> None:
    client.app.state.runtime_config = {
        "DIALER_RUNTIME_ENV": "production",
        "IDEMPOTENCY_STORE_MODE": "postgres",
        "IDEMPOTENCY_MIGRATION_STATUS": "pending",
        "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
    }

    response = client.get("/internal/hyperion/readiness")

    assert response.status_code == 200
    assert "idempotency_migration_not_approved" in response.json()["blockers"]


def test_internal_readiness_response_contains_no_secret_or_provider_material(
    client: TestClient,
) -> None:
    client.app.state.runtime_config = {
        "DIALER_RUNTIME_ENV": "staging",
        "IDEMPOTENCY_STORE_MODE": "postgres",
        "IDEMPOTENCY_MIGRATION_STATUS": "approved",
        "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
    }

    response = client.get("/internal/hyperion/readiness")
    body_text = response.text

    assert response.status_code == 200
    assert "dialer/staging/db-config" not in body_text
    assert "ELEVENLABS_API_KEY" not in body_text
    assert "DATABASE_URL" not in body_text
    assert "phone_number_id" not in body_text


@pytest.mark.asyncio
async def test_configure_postgres_idempotency_store_uses_password_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    import adapters.primary.api.routes.internal_hyperion as module

    class FakePool:
        closed = False

        async def close(self) -> None:
            self.closed = True

    class FakeStore:
        def __init__(self, pool: FakePool) -> None:
            self.pool = pool

    captured: dict[str, object] = {}
    fake_pool = FakePool()

    async def fake_create_pool(**kwargs):
        captured.update(kwargs)
        return fake_pool

    password_file = tmp_path / "dialer-db-password"
    password_file.write_text("synthetic-password-value\n", encoding="utf-8")

    monkeypatch.setattr(module.asyncpg, "create_pool", fake_create_pool)
    monkeypatch.setattr(module, "PostgresIdempotencyStore", FakeStore)

    await configure_internal_hyperion_idempotency_store(
        {
            "DIALER_RUNTIME_ENV": "staging",
            "DIALER_INTERNAL_ENDPOINTS_MODE": "dry_run_only",
            "IDEMPOTENCY_STORE_MODE": "postgres",
            "IDEMPOTENCY_MIGRATION_STATUS": "applied",
            "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
            "DIALER_DB_HOST": "hyperion-staging-dialer-db",
            "DIALER_DB_PORT": "5432",
            "DIALER_DB_NAME": "dialer_staging",
            "DIALER_DB_USER": "dialer_staging",
            "DIALER_DB_PASSWORD_FILE": str(password_file),
        }
    )

    assert captured["host"] == "hyperion-staging-dialer-db"
    assert captured["database"] == "dialer_staging"
    assert captured["password"] == "synthetic-password-value"
    assert isinstance(module._idempotency_store, FakeStore)

    await close_internal_hyperion_idempotency_store()
    assert fake_pool.closed is True


@pytest.mark.asyncio
async def test_configure_postgres_idempotency_rejects_unready_config(
    tmp_path,
) -> None:
    password_file = tmp_path / "dialer-db-password"
    password_file.write_text("synthetic-password-value\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="readiness is blocked"):
        await configure_internal_hyperion_idempotency_store(
            {
                "DIALER_RUNTIME_ENV": "staging",
                "IDEMPOTENCY_STORE_MODE": "postgres",
                "IDEMPOTENCY_MIGRATION_STATUS": "pending",
                "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
                "DIALER_DB_PASSWORD_FILE": str(password_file),
            }
        )

    await close_internal_hyperion_idempotency_store()
