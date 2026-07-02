"""Provider config resolution rehearsal model.

This model resolves only ref status. It never exposes resolved values and keeps
provider egress and live calls disabled in the sanitized repository.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from core.domain.secrets import (
    ProviderSecretRefs,
    SecretManagerResolverPort,
    SecretRefResolverPort,
    SecretResolutionSource,
)


class ProviderConfigResolutionPurpose(StrEnum):
    READINESS = "readiness"
    REHEARSAL = "rehearsal"
    FUTURE_DISPATCH = "future_dispatch"


@dataclass(frozen=True)
class ProviderConfigResolutionRequest:
    provider_name: str
    provider_secret_refs: ProviderSecretRefs = field(repr=False)
    environment: str = "test"
    purpose: ProviderConfigResolutionPurpose = ProviderConfigResolutionPurpose.READINESS
    require_resolved: bool = False


@dataclass(frozen=True)
class ProviderConfigResolution:
    provider_name: str
    refs_declared: dict[str, bool]
    resolver_mode: SecretResolutionSource
    resolution_available: bool
    resolved_count: int
    secret_manager_backend: str | None = None
    missing_refs: list[str] = field(default_factory=list)
    blocked_reasons: list[str] = field(default_factory=list)
    secret_values_exposed: bool = False
    redacted_fingerprints: list[str] = field(default_factory=list)
    provider_egress_allowed: bool = False
    live_calls_allowed: bool = False

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "refs_declared": dict(self.refs_declared),
            "resolver_mode": self.resolver_mode.value,
            "secret_manager_backend": self.secret_manager_backend,
            "resolution_available": self.resolution_available,
            "resolved_count": self.resolved_count,
            "missing_refs": list(self.missing_refs),
            "blocked_reasons": list(self.blocked_reasons),
            "secret_values_exposed": self.secret_values_exposed,
            "redacted_fingerprints": list(self.redacted_fingerprints),
            "provider_egress_allowed": self.provider_egress_allowed,
            "live_calls_allowed": self.live_calls_allowed,
        }


def build_provider_config_resolution(
    request: ProviderConfigResolutionRequest,
    resolver: SecretRefResolverPort | SecretManagerResolverPort,
) -> ProviderConfigResolution:
    refs = request.provider_secret_refs
    declared_refs = refs.all_declared_refs()
    missing_refs = refs.missing_required_blockers()
    blocked_reasons: list[str] = []
    resolved_count = 0
    redacted_fingerprints: list[str] = []
    secret_manager_backend: str | None = None

    secret_manager_health = resolver.health() if hasattr(resolver, "health") else None
    if secret_manager_health is not None:
        secret_manager_backend = secret_manager_health.backend.value
        if "secret_manager_disabled" in secret_manager_health.blockers:
            blocked_reasons.append("secret_manager_disabled")
        if "secret_manager_not_implemented" in secret_manager_health.blockers:
            blocked_reasons.append("secret_manager_not_implemented")

    for ref in declared_refs:
        result = resolver.resolve(ref)
        if result.is_resolved and result.is_available:
            resolved_count += 1
            if result.redacted_fingerprint:
                redacted_fingerprints.append(result.redacted_fingerprint)

    if request.purpose == ProviderConfigResolutionPurpose.FUTURE_DISPATCH:
        blocked_reasons.append("future_dispatch_blocked_in_sanitized")
    if request.require_resolved and missing_refs:
        blocked_reasons.append("required_refs_missing")
    if request.require_resolved and resolved_count != len(declared_refs):
        blocked_reasons.append("required_refs_not_resolved")

    resolution_available = (
        bool(declared_refs)
        and not missing_refs
        and resolved_count == len(declared_refs)
        and resolver.source != SecretResolutionSource.DISABLED
        and "secret_manager_disabled" not in blocked_reasons
        and "secret_manager_not_implemented" not in blocked_reasons
    )

    return ProviderConfigResolution(
        provider_name=request.provider_name,
        refs_declared=refs.to_presence_dict(),
        resolver_mode=resolver.source,
        secret_manager_backend=secret_manager_backend,
        resolution_available=resolution_available,
        resolved_count=resolved_count,
        missing_refs=missing_refs,
        blocked_reasons=_dedupe(blocked_reasons),
        secret_values_exposed=False,
        redacted_fingerprints=sorted(redacted_fingerprints),
        provider_egress_allowed=False,
        live_calls_allowed=False,
    )


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
