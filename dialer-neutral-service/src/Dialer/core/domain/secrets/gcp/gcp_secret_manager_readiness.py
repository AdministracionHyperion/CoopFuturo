"""Response-safe readiness for the GCP Secret Manager skeleton."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from core.domain.secrets.gcp.gcp_secret_manager_client import (
    DisabledGcpSecretManagerClient,
    FakeGcpSecretManagerClient,
    GcpSecretManagerClientPort,
)
from core.domain.secrets.gcp.gcp_secret_manager_config_policy import (
    GcpSecretManagerConfigPolicyViolation,
    validate_gcp_secret_manager_config,
)
from core.domain.secrets.gcp.gcp_secret_manager_resolver import (
    GcpSecretManagerResolver,
)
from core.domain.secrets.secret_manager_backend import SecretManagerBackend


@dataclass(frozen=True)
class GcpSecretManagerReadiness:
    backend: SecretManagerBackend = SecretManagerBackend.FUTURE_GCP_MANAGER
    backend_enabled: bool = False
    network_allowed: bool = False
    configured: bool = False
    can_resolve: bool = False
    implemented: bool = False
    stub_only: bool = True
    rehearsal_available: bool = False
    resolver_mode: str = "future_secret_manager"
    resolved_refs_count: int = 0
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    secret_values_exposed: bool = False

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "backend": self.backend.value,
            "backend_enabled": self.backend_enabled,
            "network_allowed": self.network_allowed,
            "configured": self.configured,
            "can_resolve": self.can_resolve,
            "implemented": self.implemented,
            "stub_only": self.stub_only,
            "rehearsal_available": self.rehearsal_available,
            "resolver_mode": self.resolver_mode,
            "resolved_refs_count": self.resolved_refs_count,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "secret_values_exposed": self.secret_values_exposed,
        }


def build_gcp_secret_manager_readiness(
    config: Mapping[str, Any] | None = None,
    *,
    client: GcpSecretManagerClientPort | None = None,
    allow_test_resolution: bool = False,
    resolved_refs_count: int = 0,
) -> GcpSecretManagerReadiness:
    try:
        gcp_config = validate_gcp_secret_manager_config(
            config,
            allow_test_backend=allow_test_resolution,
        )
    except GcpSecretManagerConfigPolicyViolation:
        return GcpSecretManagerReadiness(
            blockers=["invalid_gcp_secret_manager_config"],
            secret_values_exposed=False,
        )

    resolved_client = client or DisabledGcpSecretManagerClient()
    resolver = GcpSecretManagerResolver(
        gcp_config,
        client=resolved_client,
        allow_test_resolution=allow_test_resolution,
    )
    health = resolver.health()
    blockers = list(health.blockers)
    warnings = list(health.warnings)

    if not gcp_config.configured:
        blockers.append("gcp_secret_manager_refs_not_declared")
    if not allow_test_resolution:
        blockers.append("gcp_secret_manager_skeleton_only")

    rehearsal_available = (
        allow_test_resolution
        and isinstance(resolved_client, FakeGcpSecretManagerClient)
        and health.can_resolve
    )

    return GcpSecretManagerReadiness(
        backend=SecretManagerBackend.FUTURE_GCP_MANAGER,
        backend_enabled=gcp_config.backend_enabled,
        network_allowed=False,
        configured=gcp_config.configured,
        can_resolve=allow_test_resolution and health.can_resolve,
        implemented=False,
        stub_only=True,
        rehearsal_available=rehearsal_available,
        resolver_mode="fake_test" if rehearsal_available else resolver.source.value,
        resolved_refs_count=resolved_refs_count if rehearsal_available else 0,
        blockers=_dedupe(blockers),
        warnings=_dedupe(warnings),
        secret_values_exposed=False,
    )


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
