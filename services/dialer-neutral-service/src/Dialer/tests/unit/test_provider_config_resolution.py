from __future__ import annotations

import json

from core.domain.providers.provider_config_resolution import (
    ProviderConfigResolutionPurpose,
    ProviderConfigResolutionRequest,
    build_provider_config_resolution,
)
from core.domain.secrets import InMemoryTestSecretRefResolver, ProviderSecretRefs
from tests.fixtures.synthetic_provider_refs import (
    SAFE_PROVIDER_MATERIAL,
    synthetic_material_values,
    synthetic_provider_refs,
    synthetic_ref_names,
    synthetic_test_resolver,
)


def _resolution(require_resolved: bool = True):
    return build_provider_config_resolution(
        ProviderConfigResolutionRequest(
            provider_name="elevenlabs",
            provider_secret_refs=synthetic_provider_refs(),
            environment="test",
            purpose=ProviderConfigResolutionPurpose.REHEARSAL,
            require_resolved=require_resolved,
        ),
        synthetic_test_resolver(),
    )


def test_resolves_synthetic_refs_in_test_resolver() -> None:
    resolution = _resolution()

    assert resolution.resolution_available is True
    assert resolution.resolved_count == len(SAFE_PROVIDER_MATERIAL)


def test_reports_refs_declared() -> None:
    resolution = _resolution()

    assert all(resolution.refs_declared.values())
    assert resolution.refs_declared["api_key_ref_declared"] is True
    assert resolution.refs_declared["number_ref_declared"] is True


def test_reports_resolver_mode_in_memory_test() -> None:
    resolution = _resolution()

    assert resolution.resolver_mode == "in_memory_test"


def test_missing_refs_reported() -> None:
    refs = ProviderSecretRefs.from_config({"ELEVENLABS_API_KEY_REF": "safe-ref"})
    resolver = InMemoryTestSecretRefResolver(
        {"safe-ref": "TEST_ONLY_SAFE_REF"},
        allow_in_tests=True,
    )
    resolution = build_provider_config_resolution(
        ProviderConfigResolutionRequest(
            provider_name="elevenlabs",
            provider_secret_refs=refs,
            purpose=ProviderConfigResolutionPurpose.REHEARSAL,
            require_resolved=True,
        ),
        resolver,
    )

    assert "missing_elevenlabs_agent_ref" in resolution.missing_refs
    assert "required_refs_missing" in resolution.blocked_reasons


def test_future_dispatch_blocked() -> None:
    resolution = build_provider_config_resolution(
        ProviderConfigResolutionRequest(
            provider_name="elevenlabs",
            provider_secret_refs=synthetic_provider_refs(),
            purpose=ProviderConfigResolutionPurpose.FUTURE_DISPATCH,
            require_resolved=True,
        ),
        synthetic_test_resolver(),
    )

    assert "future_dispatch_blocked_in_sanitized" in resolution.blocked_reasons


def test_provider_egress_and_live_calls_remain_false() -> None:
    resolution = _resolution()

    assert resolution.provider_egress_allowed is False
    assert resolution.live_calls_allowed is False


def test_secret_values_exposed_false() -> None:
    resolution = _resolution()

    assert resolution.secret_values_exposed is False


def test_repr_and_json_do_not_expose_values() -> None:
    resolution = _resolution()
    rendered = repr(resolution) + json.dumps(resolution.to_safe_dict(), sort_keys=True)

    for material in synthetic_material_values():
        assert material not in rendered
    for ref_name in synthetic_ref_names():
        assert ref_name not in rendered


def test_redacted_fingerprints_are_status_only() -> None:
    resolution = _resolution()

    assert len(resolution.redacted_fingerprints) == len(SAFE_PROVIDER_MATERIAL)
    assert all(item.startswith("sha256:") for item in resolution.redacted_fingerprints)
