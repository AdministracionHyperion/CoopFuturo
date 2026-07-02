from __future__ import annotations

from core.domain.runtime_readiness import build_internal_endpoint_readiness


def test_test_env_memory_store_allowed() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "test",
            "IDEMPOTENCY_STORE_MODE": "memory",
        }
    )

    assert readiness.idempotency_store_mode == "memory"
    assert readiness.idempotency_ready is True
    assert readiness.dry_run_ready is True


def test_dev_env_memory_store_allowed() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "development",
            "IDEMPOTENCY_STORE_MODE": "memory",
        }
    )

    assert readiness.idempotency_ready is True
    assert "production_memory_idempotency_store_not_allowed" not in readiness.blockers


def test_staging_memory_store_allowed_for_dry_run_only() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "staging",
            "IDEMPOTENCY_STORE_MODE": "memory",
            "DIALER_INTERNAL_ENDPOINTS_MODE": "dry-run-only",
        }
    )

    assert readiness.idempotency_ready is True
    assert readiness.dry_run_ready is True
    assert "staging_memory_requires_dry_run_only" not in readiness.blockers


def test_staging_memory_store_with_live_dispatch_requested_is_blocked() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "staging",
            "IDEMPOTENCY_STORE_MODE": "memory",
            "DIALER_LIVE_DISPATCH_ENABLED": "true",
        }
    )

    assert readiness.live_dispatch_enabled is False
    assert "live_dispatch_requested_but_disabled_in_sanitized" in readiness.blockers
    assert "live_dispatch_requires_postgres_idempotency_store" in readiness.blockers


def test_production_memory_store_blocked() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "production",
            "IDEMPOTENCY_STORE_MODE": "memory",
        }
    )

    assert readiness.idempotency_ready is False
    assert readiness.dry_run_ready is False
    assert "production_memory_idempotency_store_not_allowed" in readiness.blockers


def test_production_postgres_without_migration_approved_not_ready() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "production",
            "IDEMPOTENCY_STORE_MODE": "postgres",
            "IDEMPOTENCY_MIGRATION_STATUS": "reviewed",
            "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
        }
    )

    assert readiness.idempotency_ready is False
    assert readiness.migration_ready is False
    assert "idempotency_migration_not_approved" in readiness.blockers


def test_production_postgres_ready_with_approved_migration_and_config_ref() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "production",
            "IDEMPOTENCY_STORE_MODE": "postgres",
            "IDEMPOTENCY_MIGRATION_STATUS": "approved",
            "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
        }
    )

    assert readiness.idempotency_ready is True
    assert readiness.migration_ready is True
    assert readiness.dry_run_ready is True


def test_production_provider_egress_requested_blocked() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "production",
            "IDEMPOTENCY_STORE_MODE": "postgres",
            "IDEMPOTENCY_MIGRATION_STATUS": "approved",
            "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
            "DIALER_PROVIDER_EGRESS_ENABLED": "true",
        }
    )

    assert readiness.provider_egress_enabled is False
    assert "provider_egress_requested_but_disabled_in_sanitized" in readiness.blockers


def test_production_live_dispatch_requested_blocked() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "production",
            "IDEMPOTENCY_STORE_MODE": "postgres",
            "IDEMPOTENCY_MIGRATION_STATUS": "approved",
            "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
            "DIALER_LIVE_DISPATCH_ENABLED": "true",
        }
    )

    assert readiness.live_dispatch_enabled is False
    assert readiness.dispatch_ready is False
    assert readiness.dispatch_blocked_reason == ["live_dispatch_disabled"]
    assert "live_dispatch_requested_but_disabled_in_sanitized" in readiness.blockers


def test_postgres_mode_accepts_safe_config_ref_name() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "staging",
            "IDEMPOTENCY_STORE_MODE": "postgres",
            "IDEMPOTENCY_MIGRATION_STATUS": "approved",
            "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
        }
    )

    assert readiness.idempotency_ready is True
    assert "postgres_idempotency_requires_db_config_ref" not in readiness.blockers


def test_postgres_mode_rejects_connection_string_as_config_ref() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "staging",
            "IDEMPOTENCY_STORE_MODE": "postgres",
            "IDEMPOTENCY_MIGRATION_STATUS": "approved",
            "DIALER_DB_CONFIG_REF": "postgres://<REDACTED>",
        }
    )

    assert readiness.idempotency_ready is False
    assert "postgres_idempotency_requires_db_config_ref" in readiness.blockers


def test_readiness_response_contains_no_config_values() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "production",
            "IDEMPOTENCY_STORE_MODE": "postgres",
            "IDEMPOTENCY_MIGRATION_STATUS": "approved",
            "DIALER_DB_CONFIG_REF": "dialer/staging/db-config",
            "ELEVENLABS_PROVIDER_MODE": "sandbox_candidate",
            "ELEVENLABS_API_KEY_REF": "secret-manager/staging/dialer/provider-api-key",
            "ELEVENLABS_AGENT_REF": "secret-manager/staging/dialer/provider-agent",
            "ELEVENLABS_PHONE_NUMBER_REF": "secret-manager/staging/dialer/provider-phone",
            "ELEVENLABS_WEBHOOK_SECRET_REF": "secret-manager/staging/dialer/webhook",
            "SIP_TRUNK_REF": "secret-manager/staging/dialer/sip-trunk",
        }
    )
    body = readiness.to_safe_dict()
    text = str(body)

    assert "dialer/staging/db-config" not in text
    assert "secret-manager/staging/dialer" not in text
    assert "DATABASE_URL" not in text
    assert "API_KEY" not in text
    assert "PASSWORD" not in text
    assert "phone" not in text.lower()


def test_readiness_includes_safe_elevenlabs_provider_section() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "DIALER_RUNTIME_ENV": "test",
            "IDEMPOTENCY_STORE_MODE": "memory",
        }
    )
    provider = readiness.to_safe_dict()["providers"]["elevenlabs"]

    assert provider["provider_name"] == "elevenlabs"
    assert provider["provider_mode"] == "disabled"
    assert provider["provider_egress_enabled"] is False
    assert provider["live_calls_enabled"] is False
    assert provider["sandbox_ready"] is False
    assert provider["live_ready"] is False
