"""Static runtime readiness gates for internal Hyperion endpoints.

The sanitized repo must be able to report whether its internal contracts are
safe to exercise in test/staging without touching a live provider or a real
database. These checks are intentionally config-only: they do not ping Postgres,
ElevenLabs, a VM, or any external dependency.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from core.domain.providers.elevenlabs_readiness import (
    build_elevenlabs_provider_readiness,
)
from core.domain.secrets import build_secret_manager_readiness


class IdempotencyStoreMode(StrEnum):
    MEMORY = "memory"
    POSTGRES = "postgres"
    INVALID = "invalid"


_TRUE_VALUES = {"1", "true", "yes", "on", "enabled"}
_PROD_ENVS = {"production", "prod"}
_STAGING_ENVS = {"staging", "stage", "sandbox"}
_TEST_ENVS = {"test", "testing", "ci"}
_DEV_ENVS = {"development", "dev", "local"}
_DRY_RUN_ONLY_MODES = {"dry-run-only", "dry_run_only", "dryrun", "dryrun-only"}
_LIVE_REQUEST_MODES = {"live", "dispatch", "live-dispatch", "live_dispatch"}
_DISABLED_MODES = {"disabled", "off", "false", "0"}
_MIGRATION_READY_STATUSES = {"approved", "applied"}
_POSTGRES_URL_PREFIXES = {"postgres://", "postgresql://"}


@dataclass(frozen=True)
class InternalEndpointReadiness:
    env: str
    idempotency_store_mode: str
    idempotency_ready: bool
    migration_ready: bool
    dry_run_ready: bool
    dispatch_ready: bool
    dispatch_blocked_reason: list[str]
    provider_egress_enabled: bool
    live_dispatch_enabled: bool
    secret_manager: dict[str, Any] = field(default_factory=dict)
    providers: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)

    def to_safe_dict(self) -> dict[str, Any]:
        """Return a response-safe representation with no config values."""

        return {
            "env": self.env,
            "idempotency_store_mode": self.idempotency_store_mode,
            "idempotency_ready": self.idempotency_ready,
            "migration_ready": self.migration_ready,
            "dry_run_ready": self.dry_run_ready,
            "dispatch_ready": self.dispatch_ready,
            "dispatch_blocked_reason": list(self.dispatch_blocked_reason),
            "provider_egress_enabled": self.provider_egress_enabled,
            "live_dispatch_enabled": self.live_dispatch_enabled,
            "secret_manager": dict(self.secret_manager),
            "providers": dict(self.providers),
            "warnings": list(self.warnings),
            "blockers": list(self.blockers),
        }


def build_internal_endpoint_readiness(
    config: Mapping[str, Any] | None = None,
) -> InternalEndpointReadiness:
    """Evaluate sanitized readiness gates from runtime config names only."""

    env = _runtime_env(config)
    store_mode = _idempotency_store_mode(config)
    internal_mode = _config_get(config, "DIALER_INTERNAL_ENDPOINTS_MODE", "dry-run-only")
    internal_mode_normalized = _normalize(internal_mode)
    endpoints_enabled = internal_mode_normalized not in _DISABLED_MODES
    dry_run_only = _is_dry_run_only(config, internal_mode_normalized)
    live_requested = _truthy(config, "DIALER_LIVE_DISPATCH_ENABLED") or (
        internal_mode_normalized in _LIVE_REQUEST_MODES
    )
    provider_requested = _truthy(config, "DIALER_PROVIDER_EGRESS_ENABLED")
    migration_status = _normalize(
        _config_get(config, "IDEMPOTENCY_MIGRATION_STATUS", "not_applied")
    )
    migration_ready = (
        store_mode == IdempotencyStoreMode.POSTGRES
        and migration_status in _MIGRATION_READY_STATUSES
    )

    warnings: list[str] = []
    blockers: list[str] = []
    idempotency_blockers: list[str] = []

    if not endpoints_enabled:
        blockers.append("internal_endpoints_disabled")

    if store_mode == IdempotencyStoreMode.INVALID:
        idempotency_blockers.append("invalid_idempotency_store_mode")

    if env in _PROD_ENVS and store_mode == IdempotencyStoreMode.MEMORY:
        idempotency_blockers.append("production_memory_idempotency_store_not_allowed")

    if (
        env in _STAGING_ENVS
        and store_mode == IdempotencyStoreMode.MEMORY
        and not dry_run_only
    ):
        idempotency_blockers.append("staging_memory_requires_dry_run_only")

    if store_mode == IdempotencyStoreMode.POSTGRES:
        if not _has_safe_db_config_ref(config):
            idempotency_blockers.append("postgres_idempotency_requires_db_config_ref")
        if not migration_ready:
            idempotency_blockers.append("idempotency_migration_not_approved")
    elif store_mode == IdempotencyStoreMode.MEMORY and env in (_TEST_ENVS | _DEV_ENVS):
        warnings.append("memory_idempotency_store_allowed_for_test_or_dev_only")
    elif (
        store_mode == IdempotencyStoreMode.MEMORY
        and env in _STAGING_ENVS
        and dry_run_only
    ):
        warnings.append("staging_memory_idempotency_store_allowed_for_dry_run_only")

    if live_requested:
        blockers.append("live_dispatch_requested_but_disabled_in_sanitized")
        if env in (_PROD_ENVS | _STAGING_ENVS) and store_mode != IdempotencyStoreMode.POSTGRES:
            blockers.append("live_dispatch_requires_postgres_idempotency_store")

    if provider_requested:
        blockers.append("provider_egress_requested_but_disabled_in_sanitized")

    blockers.extend(idempotency_blockers)
    idempotency_ready = not idempotency_blockers
    dry_run_ready = endpoints_enabled and idempotency_ready

    elevenlabs_readiness = build_elevenlabs_provider_readiness(config)
    secret_manager_readiness = build_secret_manager_readiness(config)

    return InternalEndpointReadiness(
        env=env,
        idempotency_store_mode=store_mode.value,
        idempotency_ready=idempotency_ready,
        migration_ready=migration_ready,
        dry_run_ready=dry_run_ready,
        dispatch_ready=False,
        dispatch_blocked_reason=["live_dispatch_disabled"],
        provider_egress_enabled=False,
        live_dispatch_enabled=False,
        secret_manager=secret_manager_readiness.to_safe_dict(),
        providers={"elevenlabs": elevenlabs_readiness.to_safe_dict()},
        warnings=warnings,
        blockers=blockers,
    )


def _runtime_env(config: Mapping[str, Any] | None) -> str:
    raw = (
        _config_get(config, "DIALER_RUNTIME_ENV")
        or _config_get(config, "APP_ENV")
        or _config_get(config, "ENV")
        or _config_get(config, "ENVIRONMENT")
        or _config_get(config, "APP_MODE")
        or "development"
    )
    env = _normalize(raw)
    if env in {"prod"}:
        return "production"
    if env in {"stage"}:
        return "staging"
    if env in {"testing", "ci"}:
        return "test"
    if env in {"dev", "local"}:
        return "development"
    return env


def _idempotency_store_mode(
    config: Mapping[str, Any] | None,
) -> IdempotencyStoreMode:
    raw = _normalize(_config_get(config, "IDEMPOTENCY_STORE_MODE", "memory"))
    if raw == IdempotencyStoreMode.MEMORY.value:
        return IdempotencyStoreMode.MEMORY
    if raw == IdempotencyStoreMode.POSTGRES.value:
        return IdempotencyStoreMode.POSTGRES
    return IdempotencyStoreMode.INVALID


def _is_dry_run_only(config: Mapping[str, Any] | None, internal_mode: str) -> bool:
    if internal_mode in _DRY_RUN_ONLY_MODES:
        return True
    if _truthy(config, "DIALER_INTERNAL_ENDPOINTS_DRY_RUN_ONLY"):
        return True
    return not (
        internal_mode in _LIVE_REQUEST_MODES
        or _truthy(config, "DIALER_LIVE_DISPATCH_ENABLED")
    )


def _has_safe_db_config_ref(config: Mapping[str, Any] | None) -> bool:
    ref = _config_get(config, "DIALER_DB_CONFIG_REF").strip()
    if not ref:
        return False
    lower = ref.lower()
    if any(lower.startswith(prefix) for prefix in _POSTGRES_URL_PREFIXES):
        return False
    unsafe_markers = ("pass" + "word=", "database" + "_url=")
    if any(marker in lower for marker in unsafe_markers):
        return False
    if "@" in ref:
        return False
    return True


def _truthy(config: Mapping[str, Any] | None, key: str) -> bool:
    return _normalize(_config_get(config, key)) in _TRUE_VALUES


def _config_get(
    config: Mapping[str, Any] | None,
    key: str,
    default: str = "",
) -> str:
    if config is None:
        return default
    value = config.get(key, default)
    return "" if value is None else str(value)


def _normalize(value: str) -> str:
    return value.strip().lower().replace(" ", "-")
