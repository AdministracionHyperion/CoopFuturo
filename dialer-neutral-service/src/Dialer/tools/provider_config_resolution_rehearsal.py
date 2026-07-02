"""Synthetic provider config resolution rehearsal.

This rehearsal validates the secret-ref boundary with in-memory TEST_ONLY
material. It does not call Secret Manager, ElevenLabs, a database, a provider,
or the network.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from adapters.secondary.elevenlabs.elevenlabs_provider_gate import (
    provider_invocation_blockers,
)
from core.domain.providers.elevenlabs_readiness import (
    build_elevenlabs_provider_readiness,
)
from core.domain.providers.provider_config_resolution import (
    ProviderConfigResolutionPurpose,
    ProviderConfigResolutionRequest,
    build_provider_config_resolution,
)
from core.domain.secrets import SecretResolutionSource
from tests.fixtures.synthetic_provider_refs import (
    SAFE_PROVIDER_MATERIAL,
    SAFE_PROVIDER_REF_CONFIG,
    synthetic_provider_refs,
    synthetic_test_resolver,
)


SENSITIVE_OUTPUT_MARKERS = (
    "ELEVENLABS_API_KEY",
    "WEBHOOK_SECRET",
    "SIP_PASSWORD",
    "DATABASE_URL",
    "-----BEGIN",
    "agent_",
    "phnum_",
    "+" + "57",
    "rawPayload",
    "rawTranscript",
    "audioUrl",
    "transcript",
)


@dataclass(frozen=True)
class ProviderConfigResolutionRehearsalResult:
    declared_refs: bool
    resolver_mode: str
    resolution_available: bool
    resolved_count: int
    provider_egress_allowed: bool
    live_calls_allowed: bool
    future_dispatch_blocked: bool
    readiness_resolver_mode: str
    readiness_secret_values_exposed: bool
    gate_blocks_provider_egress: bool
    gate_blocks_live_calls: bool
    network_used: bool = False
    provider_used: bool = False

    def safe_summary(self) -> str:
        return "\n".join(
            [
                "PROVIDER_CONFIG_RESOLUTION_REHEARSAL_PASSED",
                f"declared_refs={_bool_text(self.declared_refs)}",
                f"resolver_mode={self.resolver_mode}",
                f"resolution_available={_bool_text(self.resolution_available)}",
                f"resolved_count={self.resolved_count}",
                f"egress_allowed={_bool_text(self.provider_egress_allowed)}",
                f"live_allowed={_bool_text(self.live_calls_allowed)}",
                f"future_dispatch_blocked={_bool_text(self.future_dispatch_blocked)}",
                f"readiness_mode={self.readiness_resolver_mode}",
                f"readiness_values_exposed={_bool_text(self.readiness_secret_values_exposed)}",
                f"gate_blocks_egress={_bool_text(self.gate_blocks_provider_egress)}",
                f"gate_blocks_live={_bool_text(self.gate_blocks_live_calls)}",
                f"network_used={_bool_text(self.network_used)}",
                f"provider_used={_bool_text(self.provider_used)}",
            ]
        )


def run_provider_config_resolution_rehearsal() -> ProviderConfigResolutionRehearsalResult:
    refs = synthetic_provider_refs()
    resolver = synthetic_test_resolver()
    request = ProviderConfigResolutionRequest(
        provider_name="elevenlabs",
        provider_secret_refs=refs,
        environment="test",
        purpose=ProviderConfigResolutionPurpose.REHEARSAL,
        require_resolved=True,
    )
    resolution = build_provider_config_resolution(request, resolver)
    future_request = ProviderConfigResolutionRequest(
        provider_name="elevenlabs",
        provider_secret_refs=refs,
        environment="test",
        purpose=ProviderConfigResolutionPurpose.FUTURE_DISPATCH,
        require_resolved=True,
    )
    future_resolution = build_provider_config_resolution(future_request, resolver)
    readiness = build_elevenlabs_provider_readiness(
        SAFE_PROVIDER_REF_CONFIG,
        resolver=resolver,
    )
    blockers = provider_invocation_blockers(readiness)

    result = ProviderConfigResolutionRehearsalResult(
        declared_refs=all(resolution.refs_declared.values()),
        resolver_mode=resolution.resolver_mode.value,
        resolution_available=resolution.resolution_available,
        resolved_count=resolution.resolved_count,
        provider_egress_allowed=resolution.provider_egress_allowed,
        live_calls_allowed=resolution.live_calls_allowed,
        future_dispatch_blocked=(
            "future_dispatch_blocked_in_sanitized"
            in future_resolution.blocked_reasons
        ),
        readiness_resolver_mode=readiness.resolver_mode.value,
        readiness_secret_values_exposed=readiness.secret_values_exposed,
        gate_blocks_provider_egress="provider_egress_disabled" in blockers,
        gate_blocks_live_calls="live_calls_disabled" in blockers,
    )
    _assert_rehearsal_result(result, resolution.to_safe_dict())
    _assert_safe_output(result.safe_summary())
    return result


def main() -> int:
    try:
        result = run_provider_config_resolution_rehearsal()
    except Exception as exc:  # noqa: BLE001
        print("PROVIDER_CONFIG_RESOLUTION_REHEARSAL_FAILED")
        print(_safe_failure_message(exc))
        return 1
    print(result.safe_summary())
    return 0


def _assert_rehearsal_result(
    result: ProviderConfigResolutionRehearsalResult,
    safe_resolution: dict[str, Any],
) -> None:
    if result.declared_refs is not True:
        raise AssertionError("refs were not declared")
    if result.resolver_mode != SecretResolutionSource.IN_MEMORY_TEST.value:
        raise AssertionError("resolver was not in memory test mode")
    if result.resolution_available is not True:
        raise AssertionError("synthetic refs were not resolvable")
    if result.resolved_count != len(SAFE_PROVIDER_MATERIAL):
        raise AssertionError("resolved ref count mismatch")
    if result.provider_egress_allowed is not False:
        raise AssertionError("provider egress was allowed")
    if result.live_calls_allowed is not False:
        raise AssertionError("live calls were allowed")
    if result.future_dispatch_blocked is not True:
        raise AssertionError("future dispatch was not blocked")
    if result.readiness_resolver_mode != SecretResolutionSource.IN_MEMORY_TEST.value:
        raise AssertionError("readiness did not report test resolver mode")
    if result.readiness_secret_values_exposed is not False:
        raise AssertionError("readiness exposed values")
    if result.gate_blocks_provider_egress is not True:
        raise AssertionError("provider gate did not block egress")
    if result.gate_blocks_live_calls is not True:
        raise AssertionError("provider gate did not block live calls")
    _assert_no_material(json.dumps(safe_resolution, sort_keys=True))


def _assert_safe_output(text: str) -> None:
    lower_text = text.lower()
    _assert_no_material(text)
    for marker in SENSITIVE_OUTPUT_MARKERS:
        if marker.lower() in lower_text:
            raise AssertionError("unsafe provider marker reached output")


def _assert_no_material(text: str) -> None:
    lower_text = text.lower()
    for material in SAFE_PROVIDER_MATERIAL.values():
        if material.lower() in lower_text:
            raise AssertionError("synthetic material reached output")


def _safe_failure_message(exc: Exception) -> str:
    message = str(exc)
    if not message:
        return "validation failed"
    try:
        _assert_safe_output(message)
    except AssertionError:
        return "validation failed"
    return f"validation failed: {message}"


def _bool_text(value: bool) -> str:
    return "true" if value else "false"


if __name__ == "__main__":
    raise SystemExit(main())
