from __future__ import annotations

from core.domain.providers.elevenlabs_readiness import (
    build_elevenlabs_provider_readiness,
)
from core.domain.secrets import SecretResolutionSource
from tests.fixtures.synthetic_provider_refs import (
    SAFE_PROVIDER_REF_CONFIG,
    synthetic_material_values,
    synthetic_ref_names,
    synthetic_test_resolver,
)


def test_default_readiness_resolver_disabled() -> None:
    readiness = build_elevenlabs_provider_readiness(SAFE_PROVIDER_REF_CONFIG)

    assert readiness.resolver_mode == SecretResolutionSource.DISABLED
    assert readiness.resolver_available is False


def test_rehearsal_readiness_resolver_in_memory_test() -> None:
    readiness = build_elevenlabs_provider_readiness(
        SAFE_PROVIDER_REF_CONFIG,
        resolver=synthetic_test_resolver(),
    )

    assert readiness.resolver_mode == SecretResolutionSource.IN_MEMORY_TEST
    assert readiness.resolver_available is True
    assert readiness.required_refs_resolvable is True


def test_readiness_exposes_no_values_or_ref_names() -> None:
    readiness = build_elevenlabs_provider_readiness(
        SAFE_PROVIDER_REF_CONFIG,
        resolver=synthetic_test_resolver(),
    )
    rendered = str(readiness.to_safe_dict())

    for material in synthetic_material_values():
        assert material not in rendered
    for ref_name in synthetic_ref_names():
        assert ref_name not in rendered


def test_readiness_keeps_provider_egress_and_live_calls_false() -> None:
    readiness = build_elevenlabs_provider_readiness(
        SAFE_PROVIDER_REF_CONFIG,
        resolver=synthetic_test_resolver(),
    )

    assert readiness.provider_egress_enabled is False
    assert readiness.live_calls_enabled is False
    assert readiness.secret_values_exposed is False
