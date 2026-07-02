from __future__ import annotations

from core.domain.runtime_readiness import build_internal_endpoint_readiness
from core.domain.secrets import (
    DisabledSecretManagerResolver,
    InMemoryTestSecretManagerResolver,
    SecretManagerBackend,
    build_secret_manager_readiness,
)
from tests.fixtures.synthetic_provider_refs import (
    SAFE_PROVIDER_MATERIAL,
    synthetic_material_values,
)


def test_readiness_includes_secret_manager_section() -> None:
    readiness = build_internal_endpoint_readiness({})
    body = readiness.to_safe_dict()

    assert "secret_manager" in body
    assert body["secret_manager"]["backend"] == "disabled"


def test_default_backend_disabled() -> None:
    readiness = build_secret_manager_readiness({})

    assert readiness.backend == SecretManagerBackend.DISABLED
    assert readiness.available is False
    assert "secret_manager_disabled" in readiness.blockers


def test_secret_values_exposed_false() -> None:
    readiness = build_secret_manager_readiness(
        {"SECRET_MANAGER_BACKEND": "disabled"},
        resolver=DisabledSecretManagerResolver(),
    )

    assert readiness.secret_values_exposed is False


def test_in_memory_test_readiness_exposes_no_values() -> None:
    readiness = build_secret_manager_readiness(
        {
            "SECRET_MANAGER_BACKEND": "in_memory_test",
            "SECRET_MANAGER_CONFIG_REF": "hyperion/test/secret-manager/config",
            "SECRET_MANAGER_ENVIRONMENT": "test",
        },
        resolver=InMemoryTestSecretManagerResolver(
            SAFE_PROVIDER_MATERIAL,
            allow_in_tests=True,
        ),
        allow_in_memory_test=True,
    )
    rendered = str(readiness.to_safe_dict())

    assert readiness.available is True
    assert readiness.can_resolve is True
    for material in synthetic_material_values():
        assert material not in rendered


def test_provider_readiness_reflects_resolver_disabled() -> None:
    readiness = build_internal_endpoint_readiness({})
    provider = readiness.providers["elevenlabs"]

    assert readiness.secret_manager["backend"] == "disabled"
    assert provider["resolver_mode"] == "disabled"
    assert provider["provider_egress_enabled"] is False
