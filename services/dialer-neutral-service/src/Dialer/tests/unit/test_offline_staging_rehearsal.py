from __future__ import annotations

import copy

import pytest
from fastapi.testclient import TestClient

from tools.offline_staging_dry_run_rehearsal import (
    build_offline_test_app,
    load_safe_dry_run_payload,
    main,
    run_offline_staging_dry_run_rehearsal,
)


@pytest.fixture
def rehearsal_result():
    return run_offline_staging_dry_run_rehearsal()


def test_rehearsal_exits_successfully_in_safe_offline_mode(capsys) -> None:
    exit_code = main()
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "OFFLINE_STAGING_DRY_RUN_REHEARSAL_PASSED" in output


def test_rehearsal_readiness_check_passes(rehearsal_result) -> None:
    readiness = rehearsal_result.readiness

    assert readiness["dry_run_ready"] is True
    assert readiness["dispatch_ready"] is False
    assert readiness["provider_egress_enabled"] is False
    assert readiness["live_dispatch_enabled"] is False


def test_rehearsal_dry_run_accepts_safe_payload(rehearsal_result) -> None:
    dry_run = rehearsal_result.dry_run

    assert dry_run["status"] == "dry_run_accepted"
    assert dry_run["provider_egress"] is False
    assert dry_run["would_call_provider"] is False


def test_rehearsal_idempotency_replay_and_conflict(rehearsal_result) -> None:
    assert rehearsal_result.replay == rehearsal_result.dry_run
    assert rehearsal_result.conflict_status_code == 409


def test_rehearsal_dispatch_stays_blocked(rehearsal_result) -> None:
    dispatch = rehearsal_result.dispatch

    assert dispatch["status"] == "blocked"
    assert dispatch["reason"] == "live_dispatch_disabled"
    assert dispatch["provider_egress"] is False
    assert dispatch["would_call_provider"] is False


def test_rehearsal_uses_no_network_db_or_provider(rehearsal_result) -> None:
    assert rehearsal_result.network_used is False
    assert rehearsal_result.db_used is False
    assert rehearsal_result.provider_used is False


def test_rehearsal_output_contains_no_secrets_phone_or_provider_ids(
    rehearsal_result,
) -> None:
    output = rehearsal_result.safe_summary()
    lowered = output.lower()

    assert "secret" not in lowered
    assert "phone" not in lowered
    assert "agent_id" not in output
    assert "phone_number_id" not in output
    assert "phnum_" not in output
    assert "+57" not in output


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("phone", "[PHONE_REDACTED]"),
        ("phoneNumber", "[PHONE_REDACTED]"),
        ("to_number", "[PHONE_REDACTED]"),
        ("from_number", "[PHONE_REDACTED]"),
        ("agent_id", "agent_REDACTEDREAL123456"),
        ("phone_number_id", "phnum_REDACTEDREAL123456"),
        ("rawPayload", {"safe": False}),
    ],
)
def test_dangerous_fields_in_fixture_are_rejected(field: str, value) -> None:
    app = build_offline_test_app()
    client = TestClient(app)
    payload = copy.deepcopy(load_safe_dry_run_payload())
    payload[field] = value

    response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": payload["idempotency_key"]},
    )

    assert response.status_code == 400


def test_rehearsal_does_not_require_env_file_db_or_provider_config(
    monkeypatch,
) -> None:
    monkeypatch.delenv("DIALER_DB_CONFIG_REF", raising=False)
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("AUTH_JWT_SECRET", raising=False)

    result = run_offline_staging_dry_run_rehearsal()

    assert result.db_used is False
    assert result.provider_used is False
