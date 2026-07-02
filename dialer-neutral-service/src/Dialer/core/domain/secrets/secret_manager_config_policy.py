"""Config policy for the disabled Secret Manager contract."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from core.domain.secrets.secret_manager_backend import (
    FUTURE_SECRET_MANAGER_BACKENDS,
    SecretManagerBackend,
    SecretManagerBackendPolicy,
    SecretManagerBackendPolicyViolation,
    build_secret_manager_backend_policy,
    parse_secret_manager_backend,
)
from core.domain.secrets.secret_ref import SecretRef
from core.domain.secrets.secret_ref_policy import SecretRefPolicyViolation


ALLOWED_SECRET_MANAGER_CONFIG_FIELDS = frozenset(
    {
        "SECRET_MANAGER_BACKEND",
        "SECRET_MANAGER_CONFIG_REF",
        "SECRET_MANAGER_ENVIRONMENT",
        "SECRET_MANAGER_PROJECT_REF",
        "SECRET_MANAGER_ACCOUNT_REF",
    }
)
_RAW_CREDENTIAL_FIELDS = (
    "SECRET_MANAGER_TOKEN",
    "SECRET_MANAGER_API_KEY",
    "SECRET_MANAGER_PASSWORD",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AZURE_CLIENT_SECRET",
)
_CREDENTIAL_URL_RE = re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s:@]+@", re.I)
_PRIVATE_KEY_RE = re.compile(
    r"-{5}BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-{5}",
    re.I,
)
_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:gh[pousr]|sk|xi|ya29)[_-][A-Za-z0-9_:-]{12,}",
    re.I,
)
_SERVICE_ACCOUNT_JSON_MARKERS = (
    '"type": "service_account"',
    '"private_key_id"',
    '"client_email"',
)


class SecretManagerConfigPolicyViolation(ValueError):
    """Raised when Secret Manager config carries real-looking credentials."""


@dataclass(frozen=True)
class SecretManagerConfigPolicy:
    backend: SecretManagerBackend = SecretManagerBackend.DISABLED
    environment: str = "test"
    config_ref_present: bool = False
    project_ref_present: bool = False
    account_ref_present: bool = False
    backend_policy: SecretManagerBackendPolicy = field(
        default_factory=SecretManagerBackendPolicy
    )
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "backend": self.backend.value,
            "environment": self.environment,
            "config_ref_present": self.config_ref_present,
            "project_ref_present": self.project_ref_present,
            "account_ref_present": self.account_ref_present,
            "backend_policy": self.backend_policy.to_safe_dict(),
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
        }


def validate_secret_manager_config_policy(
    config: Mapping[str, Any] | None = None,
    *,
    strict_keys: bool = False,
    allow_in_memory_test: bool = False,
) -> SecretManagerConfigPolicy:
    config = config or {}
    if strict_keys:
        unknown = sorted(
            key
            for key in config
            if key not in ALLOWED_SECRET_MANAGER_CONFIG_FIELDS
            and key not in _RAW_CREDENTIAL_FIELDS
        )
        if unknown:
            raise SecretManagerConfigPolicyViolation(
                "unknown Secret Manager config field"
            )

    _reject_raw_credentials(config)
    backend = _backend(config)
    environment = _environment(config)
    config_ref_present = _ref_present(config, "SECRET_MANAGER_CONFIG_REF")
    project_ref_present = _ref_present(config, "SECRET_MANAGER_PROJECT_REF")
    account_ref_present = _ref_present(config, "SECRET_MANAGER_ACCOUNT_REF")
    configured = config_ref_present or project_ref_present or account_ref_present
    blockers: list[str] = []
    warnings: list[str] = []

    for field in (
        "SECRET_MANAGER_CONFIG_REF",
        "SECRET_MANAGER_PROJECT_REF",
        "SECRET_MANAGER_ACCOUNT_REF",
    ):
        _validate_ref_field(config, field)

    try:
        backend_policy = build_secret_manager_backend_policy(
            backend,
            environment=environment,
            configured=config_ref_present,
            allow_in_memory_test=allow_in_memory_test,
        )
    except SecretManagerBackendPolicyViolation as exc:
        raise SecretManagerConfigPolicyViolation(str(exc)) from exc

    blockers.extend(backend_policy.blockers)
    warnings.extend(backend_policy.warnings)
    if backend in FUTURE_SECRET_MANAGER_BACKENDS and not config_ref_present:
        blockers.append("secret_manager_config_ref_required")
    if backend == SecretManagerBackend.DISABLED and configured:
        warnings.append("secret_manager_refs_present_while_disabled")

    return SecretManagerConfigPolicy(
        backend=backend,
        environment=environment,
        config_ref_present=config_ref_present,
        project_ref_present=project_ref_present,
        account_ref_present=account_ref_present,
        backend_policy=backend_policy,
        blockers=_dedupe(blockers),
        warnings=_dedupe(warnings),
    )


def _backend(config: Mapping[str, Any]) -> SecretManagerBackend:
    try:
        return parse_secret_manager_backend(_config_get(config, "SECRET_MANAGER_BACKEND"))
    except SecretManagerBackendPolicyViolation as exc:
        raise SecretManagerConfigPolicyViolation(str(exc)) from exc


def _environment(config: Mapping[str, Any]) -> str:
    return (
        _config_get(config, "SECRET_MANAGER_ENVIRONMENT")
        or _config_get(config, "DIALER_RUNTIME_ENV")
        or _config_get(config, "ENVIRONMENT")
        or "test"
    ).strip().lower()


def _ref_present(config: Mapping[str, Any], field: str) -> bool:
    return bool(_config_get(config, field).strip())


def _validate_ref_field(config: Mapping[str, Any], field: str) -> None:
    value = _config_get(config, field).strip()
    if not value:
        return
    try:
        SecretRef(value)
    except SecretRefPolicyViolation as exc:
        raise SecretManagerConfigPolicyViolation(str(exc)) from exc


def _reject_raw_credentials(config: Mapping[str, Any]) -> None:
    for key, raw_value in config.items():
        value = "" if raw_value is None else str(raw_value)
        if key in _RAW_CREDENTIAL_FIELDS and value.strip():
            raise SecretManagerConfigPolicyViolation(
                "raw Secret Manager credential is not allowed"
            )
        if _contains_credential_material(value):
            raise SecretManagerConfigPolicyViolation(
                "Secret Manager config contains credential-like material"
            )


def _contains_credential_material(value: str) -> bool:
    stripped = value.strip()
    if not stripped:
        return False
    return (
        bool(_CREDENTIAL_URL_RE.search(stripped))
        or bool(_PRIVATE_KEY_RE.search(stripped))
        or bool(_TOKEN_RE.search(stripped))
        or any(marker in stripped for marker in _SERVICE_ACCOUNT_JSON_MARKERS)
    )


def _config_get(
    config: Mapping[str, Any] | None,
    key: str,
    default: str = "",
) -> str:
    if config is None:
        return default
    value = config.get(key, default)
    return "" if value is None else str(value)


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
