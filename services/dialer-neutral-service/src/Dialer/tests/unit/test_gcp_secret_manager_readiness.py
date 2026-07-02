from __future__ import annotations

from core.domain.runtime_readiness import build_internal_endpoint_readiness
from core.domain.secrets import (
    FakeGcpSecretManagerClient,
    GcpSecretManagerConfig,
    GcpSecretManagerResolver,
    SecretRef,
    build_gcp_secret_manager_readiness,
)
from core.domain.secrets.secret_manager_readiness import build_secret_manager_readiness


def test_default_readiness_backend_disabled() -> None:
    readiness = build_secret_manager_readiness({})
    body = readiness.to_safe_dict()

    assert body["backend"] == "disabled"
    assert body["gcp"]["network_allowed"] is False
    assert body["gcp"]["can_resolve"] is False


def test_future_gcp_readiness_network_allowed_false() -> None:
    readiness = build_gcp_secret_manager_readiness(
        {
            "SECRET_MANAGER_BACKEND": "future_gcp_secret_manager",
            "SECRET_MANAGER_CONFIG_REF": "hyperion/test/secret-manager/config",
            "GCP_SECRET_MANAGER_CONFIG_REF": "hyperion/test/gcp-config",
        }
    )

    assert readiness.network_allowed is False
    assert readiness.implemented is False
    assert readiness.stub_only is True


def test_can_resolve_false_by_default() -> None:
    readiness = build_gcp_secret_manager_readiness(
        {"GCP_SECRET_MANAGER_CONFIG_REF": "hyperion/test/gcp-config"}
    )

    assert readiness.can_resolve is False
    assert "gcp_secret_manager_skeleton_only" in readiness.blockers


def test_secret_values_exposed_false() -> None:
    readiness = build_gcp_secret_manager_readiness({})

    assert readiness.secret_values_exposed is False


def test_no_credential_values_in_readiness() -> None:
    material = "TEST_ONLY_GCP_ALIAS"
    ref = SecretRef("hyperion/test/gcp/ref")
    readiness = build_gcp_secret_manager_readiness(
        {
            "GCP_SECRET_MANAGER_BACKEND_ENABLED": "true",
            "GCP_SECRET_MANAGER_CONFIG_REF": "hyperion/test/gcp-config",
        },
        client=FakeGcpSecretManagerClient({ref.name: material}, allow_in_tests=True),
        allow_test_resolution=True,
    )

    assert material not in str(readiness.to_safe_dict())


def test_runtime_provider_egress_and_live_calls_false() -> None:
    readiness = build_internal_endpoint_readiness(
        {
            "SECRET_MANAGER_BACKEND": "future_gcp_secret_manager",
            "SECRET_MANAGER_CONFIG_REF": "hyperion/test/secret-manager/config",
            "GCP_SECRET_MANAGER_CONFIG_REF": "hyperion/test/gcp-config",
        }
    )
    body = readiness.to_safe_dict()

    assert body["secret_manager"]["gcp"]["network_allowed"] is False
    assert body["provider_egress_enabled"] is False
    assert body["live_dispatch_enabled"] is False


def test_fake_resolver_no_gcp_or_secret_manager_call() -> None:
    ref = SecretRef("hyperion/test/gcp/ref")
    client = FakeGcpSecretManagerClient(
        {ref.name: "TEST_ONLY_GCP_ALIAS"},
        allow_in_tests=True,
    )
    resolver = GcpSecretManagerResolver(
        GcpSecretManagerConfig(backend_enabled=True),
        client=client,
        allow_test_resolution=True,
    )

    assert resolver.resolve(ref).is_resolved is True
    assert client.health().network_calls == 0
    assert client.health().network_allowed is False
