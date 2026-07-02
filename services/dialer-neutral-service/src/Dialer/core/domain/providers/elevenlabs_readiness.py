"""ElevenLabs provider readiness model for the sanitized repo."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from core.domain.providers.elevenlabs_config_policy import (
    ElevenLabsConfigPolicyViolation,
    validate_elevenlabs_config_policy,
)
from core.domain.secrets import (
    DisabledSecretRefResolver,
    ProviderSecretRefs,
    SecretRefResolverPort,
    SecretResolutionSource,
)


class ElevenLabsProviderMode(StrEnum):
    DISABLED = "disabled"
    SANDBOX_CANDIDATE = "sandbox_candidate"
    FUTURE_LIVE = "future_live"


@dataclass(frozen=True)
class ElevenLabsProviderReadiness:
    provider_name: str = "elevenlabs"
    provider_mode: ElevenLabsProviderMode = ElevenLabsProviderMode.DISABLED
    provider_egress_enabled: bool = False
    live_calls_enabled: bool = False
    api_key_ref_declared: bool = False
    agent_ref_declared: bool = False
    phone_number_ref_declared: bool = False
    webhook_secret_ref_declared: bool = False
    sip_trunk_ref_declared: bool = False
    api_key_ref_present: bool = False
    agent_ref_present: bool = False
    phone_number_ref_present: bool = False
    webhook_secret_ref_present: bool = False
    sip_trunk_ref_present: bool = False
    resolver_available: bool = False
    resolver_mode: SecretResolutionSource = SecretResolutionSource.DISABLED
    required_refs_resolvable: bool = False
    secret_values_exposed: bool = False
    sandbox_ready: bool = False
    live_ready: bool = False
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "provider_mode": self.provider_mode.value,
            "provider_egress_enabled": self.provider_egress_enabled,
            "live_calls_enabled": self.live_calls_enabled,
            "api_key_ref_declared": self.api_key_ref_declared,
            "agent_ref_declared": self.agent_ref_declared,
            "number_ref_declared": self.phone_number_ref_declared,
            "webhook_secret_ref_declared": self.webhook_secret_ref_declared,
            "sip_trunk_ref_declared": self.sip_trunk_ref_declared,
            "resolver_available": self.resolver_available,
            "resolver_mode": self.resolver_mode.value,
            "required_refs_resolvable": self.required_refs_resolvable,
            "secret_values_exposed": self.secret_values_exposed,
            "sandbox_ready": self.sandbox_ready,
            "live_ready": self.live_ready,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
        }


def build_elevenlabs_provider_readiness(
    config: Mapping[str, Any] | None = None,
    *,
    resolver: SecretRefResolverPort | None = None,
) -> ElevenLabsProviderReadiness:
    """Build response-safe ElevenLabs readiness from config names only."""

    resolver = resolver or DisabledSecretRefResolver()
    try:
        policy = validate_elevenlabs_config_policy(config)
    except ElevenLabsConfigPolicyViolation:
        return ElevenLabsProviderReadiness(
            blockers=["invalid_elevenlabs_config_policy"],
        )

    mode = ElevenLabsProviderMode(policy.provider_mode)
    blockers = list(policy.blockers)
    warnings = list(policy.warnings)
    refs: ProviderSecretRefs = policy.provider_secret_refs
    resolver_mode = resolver.source
    resolver_available = resolver_mode != SecretResolutionSource.DISABLED
    required_refs_resolvable = _required_refs_resolvable(refs, resolver)

    if mode == ElevenLabsProviderMode.DISABLED:
        blockers.append("provider_mode_disabled")
    if resolver_mode == SecretResolutionSource.DISABLED:
        blockers.append("secret_ref_resolver_disabled")

    sandbox_refs_present = (
        refs.api_key_ref_declared
        and refs.agent_ref_declared
        and refs.phone_number_ref_declared
        and refs.webhook_secret_ref_declared
        and refs.sip_trunk_ref_declared
    )
    if sandbox_refs_present and not required_refs_resolvable:
        blockers.append("secret_ref_resolver_unavailable")
    if mode == ElevenLabsProviderMode.SANDBOX_CANDIDATE and sandbox_refs_present:
        sandbox_ready = required_refs_resolvable and not any(
            blocker
            for blocker in blockers
            if blocker.startswith("missing_")
            or blocker.endswith("_blocked_in_sanitized")
            or blocker.endswith("_disabled")
            or blocker.endswith("_unavailable")
        )
    else:
        sandbox_ready = False

    if mode == ElevenLabsProviderMode.FUTURE_LIVE:
        blockers.append("live_ready_false_in_sanitized_repo")

    return ElevenLabsProviderReadiness(
        provider_mode=mode,
        provider_egress_enabled=False,
        live_calls_enabled=False,
        api_key_ref_declared=refs.api_key_ref_declared,
        agent_ref_declared=refs.agent_ref_declared,
        phone_number_ref_declared=refs.phone_number_ref_declared,
        webhook_secret_ref_declared=refs.webhook_secret_ref_declared,
        sip_trunk_ref_declared=refs.sip_trunk_ref_declared,
        api_key_ref_present=refs.api_key_ref_declared,
        agent_ref_present=refs.agent_ref_declared,
        phone_number_ref_present=refs.phone_number_ref_declared,
        webhook_secret_ref_present=refs.webhook_secret_ref_declared,
        sip_trunk_ref_present=refs.sip_trunk_ref_declared,
        resolver_available=resolver_available,
        resolver_mode=resolver_mode,
        required_refs_resolvable=required_refs_resolvable,
        secret_values_exposed=False,
        sandbox_ready=sandbox_ready,
        live_ready=False,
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


def _required_refs_resolvable(
    refs: ProviderSecretRefs,
    resolver: SecretRefResolverPort,
) -> bool:
    required = refs.required_refs()
    if any(ref is None for ref in required):
        return False
    return all(resolver.can_resolve(ref) for ref in refs.declared_required_refs())
