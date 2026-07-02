"""Response-safe Secret Manager readiness."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from core.domain.secrets.secret_manager_backend import SecretManagerBackend
from core.domain.secrets.gcp.gcp_secret_manager_readiness import (
    build_gcp_secret_manager_readiness,
)
from core.domain.secrets.secret_manager_config_policy import (
    SecretManagerConfigPolicyViolation,
    validate_secret_manager_config_policy,
)
from core.domain.secrets.secret_manager_resolver import (
    DisabledSecretManagerResolver,
    SecretManagerHealth,
    SecretManagerResolverPort,
)


@dataclass(frozen=True)
class SecretManagerReadiness:
    backend: SecretManagerBackend = SecretManagerBackend.DISABLED
    configured: bool = False
    available: bool = False
    can_resolve: bool = False
    secret_values_exposed: bool = False
    gcp: dict[str, Any] = field(default_factory=dict)
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "backend": self.backend.value,
            "configured": self.configured,
            "available": self.available,
            "can_resolve": self.can_resolve,
            "secret_values_exposed": self.secret_values_exposed,
            "gcp": dict(self.gcp),
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
        }


def build_secret_manager_readiness(
    config: Mapping[str, Any] | None = None,
    *,
    resolver: SecretManagerResolverPort | None = None,
    allow_in_memory_test: bool = False,
) -> SecretManagerReadiness:
    resolver = resolver or DisabledSecretManagerResolver()
    try:
        policy = validate_secret_manager_config_policy(
            config,
            allow_in_memory_test=allow_in_memory_test,
        )
    except SecretManagerConfigPolicyViolation:
        return SecretManagerReadiness(blockers=["invalid_secret_manager_config"])

    health: SecretManagerHealth = resolver.health()
    gcp_readiness = build_gcp_secret_manager_readiness(config)
    blockers = list(policy.blockers)
    warnings = list(policy.warnings)
    blockers.extend(health.blockers)
    warnings.extend(health.warnings)

    return SecretManagerReadiness(
        backend=policy.backend,
        configured=policy.config_ref_present
        or policy.project_ref_present
        or policy.account_ref_present,
        available=health.available and policy.backend_policy.implemented,
        can_resolve=health.can_resolve and policy.backend_policy.implemented,
        secret_values_exposed=False,
        gcp=gcp_readiness.to_safe_dict(),
        blockers=_dedupe(blockers),
        warnings=_dedupe(warnings),
    )


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
