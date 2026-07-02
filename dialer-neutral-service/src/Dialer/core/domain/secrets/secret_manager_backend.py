"""Secret Manager backend policy for the sanitized dialer."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class SecretManagerBackend(StrEnum):
    DISABLED = "disabled"
    FUTURE_GCP_MANAGER = "future_gcp_secret_manager"
    FUTURE_AWS_MANAGER = "future_aws_secrets_manager"
    FUTURE_AZURE_VAULT = "future_azure_key_vault"
    FUTURE_GITHUB_ENVIRONMENT = "future_github_environment_secrets"
    FUTURE_DOPPLER = "future_doppler"
    FUTURE_ONEPASS = "future_onepassword"
    FUTURE_VAULT = "future_vault"
    IN_MEMORY_TEST = "in_memory_test"


FUTURE_SECRET_MANAGER_BACKENDS = frozenset(
    {
        SecretManagerBackend.FUTURE_GCP_MANAGER,
        SecretManagerBackend.FUTURE_AWS_MANAGER,
        SecretManagerBackend.FUTURE_AZURE_VAULT,
        SecretManagerBackend.FUTURE_GITHUB_ENVIRONMENT,
        SecretManagerBackend.FUTURE_DOPPLER,
        SecretManagerBackend.FUTURE_ONEPASS,
        SecretManagerBackend.FUTURE_VAULT,
    }
)

_PRODUCTION_ENVS = {"prod", "production"}


class SecretManagerBackendPolicyViolation(ValueError):
    """Raised when a backend is not allowed in the current boundary."""


@dataclass(frozen=True)
class SecretManagerBackendPolicy:
    backend: SecretManagerBackend = SecretManagerBackend.DISABLED
    environment: str = "test"
    configured: bool = False
    implemented: bool = False
    provider_egress_allowed: bool = False
    live_calls_allowed: bool = False
    secret_values_exposed: bool = False
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_safe_dict(self) -> dict[str, str | bool | list[str]]:
        return {
            "backend": self.backend.value,
            "environment": self.environment,
            "configured": self.configured,
            "implemented": self.implemented,
            "provider_egress_allowed": self.provider_egress_allowed,
            "live_calls_allowed": self.live_calls_allowed,
            "secret_values_exposed": self.secret_values_exposed,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
        }


def build_secret_manager_backend_policy(
    backend: SecretManagerBackend | str | None = None,
    *,
    environment: str = "test",
    configured: bool = False,
    allow_in_memory_test: bool = False,
) -> SecretManagerBackendPolicy:
    resolved_backend = parse_secret_manager_backend(backend)
    normalized_env = _normalize_environment(environment)
    blockers: list[str] = []
    warnings: list[str] = []
    implemented = False

    if resolved_backend == SecretManagerBackend.DISABLED:
        blockers.append("secret_manager_disabled")
    elif resolved_backend == SecretManagerBackend.IN_MEMORY_TEST:
        if not allow_in_memory_test:
            blockers.append("in_memory_test_backend_not_allowed")
        if normalized_env in _PRODUCTION_ENVS:
            blockers.append("production_in_memory_test_backend_not_allowed")
        implemented = allow_in_memory_test and normalized_env not in _PRODUCTION_ENVS
    elif resolved_backend in FUTURE_SECRET_MANAGER_BACKENDS:
        blockers.append("secret_manager_not_implemented")
        if not configured:
            blockers.append("secret_manager_config_ref_required")
    else:
        raise SecretManagerBackendPolicyViolation("unsupported Secret Manager backend")

    if resolved_backend == SecretManagerBackend.IN_MEMORY_TEST:
        warnings.append("in_memory_test_secret_manager_test_only")

    return SecretManagerBackendPolicy(
        backend=resolved_backend,
        environment=normalized_env,
        configured=configured,
        implemented=implemented,
        provider_egress_allowed=False,
        live_calls_allowed=False,
        secret_values_exposed=False,
        blockers=_dedupe(blockers),
        warnings=_dedupe(warnings),
    )


def parse_secret_manager_backend(
    backend: SecretManagerBackend | str | None,
) -> SecretManagerBackend:
    if backend is None or str(backend).strip() == "":
        return SecretManagerBackend.DISABLED
    if isinstance(backend, SecretManagerBackend):
        return backend
    normalized = str(backend).strip().lower().replace("-", "_").replace(" ", "_")
    try:
        return SecretManagerBackend(normalized)
    except ValueError as exc:
        raise SecretManagerBackendPolicyViolation(
            "invalid Secret Manager backend"
        ) from exc


def _normalize_environment(environment: str) -> str:
    normalized = str(environment or "test").strip().lower().replace(" ", "-")
    if normalized == "prod":
        return "production"
    if normalized in {"ci", "testing"}:
        return "test"
    return normalized


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
