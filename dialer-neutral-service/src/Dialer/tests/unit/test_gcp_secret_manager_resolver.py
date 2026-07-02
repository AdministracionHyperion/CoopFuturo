from __future__ import annotations

from core.domain.secrets import (
    FakeGcpSecretManagerClient,
    GcpSecretManagerConfig,
    GcpSecretManagerResolver,
    SecretManagerBackend,
    SecretRef,
)


def test_default_resolver_cannot_resolve() -> None:
    resolver = GcpSecretManagerResolver()
    ref = SecretRef("hyperion/test/gcp/ref")

    assert resolver.can_resolve(ref) is False
    assert resolver.resolve(ref).is_available is False


def test_future_gcp_resolver_returns_not_implemented_unavailable() -> None:
    resolver = GcpSecretManagerResolver(
        GcpSecretManagerConfig(config_ref=SecretRef("hyperion/test/gcp-config"))
    )

    health = resolver.health()

    assert "secret_manager_not_implemented" in health.blockers
    assert health.available is False


def test_fake_test_resolver_can_resolve_test_only_refs() -> None:
    ref = SecretRef("hyperion/test/gcp/ref")
    resolver = GcpSecretManagerResolver(
        GcpSecretManagerConfig(
            backend_enabled=True,
            config_ref=SecretRef("hyperion/test/gcp-config"),
        ),
        client=FakeGcpSecretManagerClient(
            {ref.name: "TEST_ONLY_GCP_ALIAS"},
            allow_in_tests=True,
        ),
        allow_test_resolution=True,
    )

    assert resolver.can_resolve(ref) is True
    assert resolver.resolve(ref).is_resolved is True


def test_resolver_output_does_not_expose_values() -> None:
    material = "TEST_ONLY_GCP_ALIAS"
    ref = SecretRef("hyperion/test/gcp/ref")
    resolver = GcpSecretManagerResolver(
        GcpSecretManagerConfig(backend_enabled=True),
        client=FakeGcpSecretManagerClient({ref.name: material}, allow_in_tests=True),
        allow_test_resolution=True,
    )
    rendered = repr(resolver.resolve(ref)) + str(resolver.describe(ref))

    assert material not in rendered


def test_backend_maps_to_future_gcp_secret_manager() -> None:
    resolver = GcpSecretManagerResolver()

    assert resolver.backend == SecretManagerBackend.FUTURE_GCP_MANAGER
    assert resolver.health().backend.value == "future_gcp_secret_manager"
