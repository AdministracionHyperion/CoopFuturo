from __future__ import annotations

from core.domain.providers.provider_config_resolution import (
    ProviderConfigResolutionPurpose,
    ProviderConfigResolutionRequest,
    build_provider_config_resolution,
)
from core.domain.secrets import (
    DisabledSecretManagerResolver,
    FutureSecretManagerResolver,
    InMemoryTestSecretManagerResolver,
    SecretManagerBackend,
)
from tests.fixtures.synthetic_provider_refs import (
    SAFE_PROVIDER_MATERIAL,
    synthetic_material_values,
    synthetic_provider_refs,
)


def _request(require_resolved: bool = True) -> ProviderConfigResolutionRequest:
    return ProviderConfigResolutionRequest(
        provider_name="elevenlabs",
        provider_secret_refs=synthetic_provider_refs(),
        purpose=ProviderConfigResolutionPurpose.REHEARSAL,
        require_resolved=require_resolved,
    )


def test_disabled_secret_manager_blocks_resolution() -> None:
    resolution = build_provider_config_resolution(
        _request(),
        DisabledSecretManagerResolver(),
    )

    assert resolution.resolution_available is False
    assert "secret_manager_disabled" in resolution.blocked_reasons


def test_future_backend_blocks_resolution_as_not_implemented() -> None:
    resolution = build_provider_config_resolution(
        _request(),
        FutureSecretManagerResolver(
            SecretManagerBackend.FUTURE_GCP_MANAGER,
            config_refs={"config": "hyperion/test/secret-manager/config"},
        ),
    )

    assert resolution.resolution_available is False
    assert "secret_manager_not_implemented" in resolution.blocked_reasons


def test_in_memory_test_can_resolve_test_only_refs() -> None:
    resolution = build_provider_config_resolution(
        _request(),
        InMemoryTestSecretManagerResolver(
            SAFE_PROVIDER_MATERIAL,
            allow_in_tests=True,
        ),
    )

    assert resolution.resolution_available is True
    assert resolution.resolved_count == len(SAFE_PROVIDER_MATERIAL)
    assert resolution.secret_manager_backend == "in_memory_test"


def test_provider_egress_and_live_calls_false() -> None:
    resolution = build_provider_config_resolution(
        _request(),
        InMemoryTestSecretManagerResolver(
            SAFE_PROVIDER_MATERIAL,
            allow_in_tests=True,
        ),
    )

    assert resolution.provider_egress_allowed is False
    assert resolution.live_calls_allowed is False


def test_output_does_not_expose_values() -> None:
    resolution = build_provider_config_resolution(
        _request(),
        InMemoryTestSecretManagerResolver(
            SAFE_PROVIDER_MATERIAL,
            allow_in_tests=True,
        ),
    )
    rendered = repr(resolution) + str(resolution.to_safe_dict())

    for material in synthetic_material_values():
        assert material not in rendered
