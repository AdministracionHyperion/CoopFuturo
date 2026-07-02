from __future__ import annotations

from core.domain.secrets import (
    GcpSecretManagerResolver,
    SecretManagerBackend,
    build_secret_manager_backend_policy,
    build_secret_manager_readiness,
)


def test_future_gcp_backend_value_mapping() -> None:
    assert SecretManagerBackend.FUTURE_GCP_MANAGER.value == "future_gcp_secret_manager"


def test_future_gcp_backend_policy_remains_not_implemented() -> None:
    policy = build_secret_manager_backend_policy(
        SecretManagerBackend.FUTURE_GCP_MANAGER,
        configured=True,
    )

    assert policy.implemented is False
    assert policy.provider_egress_allowed is False
    assert policy.live_calls_allowed is False
    assert "secret_manager_not_implemented" in policy.blockers


def test_gcp_resolver_uses_future_gcp_backend() -> None:
    resolver = GcpSecretManagerResolver()

    assert resolver.backend == SecretManagerBackend.FUTURE_GCP_MANAGER
    assert resolver.health().backend == SecretManagerBackend.FUTURE_GCP_MANAGER


def test_secret_manager_readiness_includes_gcp_mapping() -> None:
    readiness = build_secret_manager_readiness(
        {
            "SECRET_MANAGER_BACKEND": "future_gcp_secret_manager",
            "SECRET_MANAGER_CONFIG_REF": "hyperion/test/secret-manager/config",
            "GCP_SECRET_MANAGER_CONFIG_REF": "hyperion/test/gcp-config",
        }
    )
    body = readiness.to_safe_dict()

    assert body["backend"] == "future_gcp_secret_manager"
    assert body["gcp"]["backend"] == "future_gcp_secret_manager"
    assert body["gcp"]["implemented"] is False
