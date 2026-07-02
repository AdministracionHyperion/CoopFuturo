from __future__ import annotations

from core.domain.secrets import (
    FUTURE_SECRET_MANAGER_BACKENDS,
    SecretManagerBackend,
    build_secret_manager_backend_policy,
)


def test_default_backend_disabled() -> None:
    policy = build_secret_manager_backend_policy()

    assert policy.backend == SecretManagerBackend.DISABLED
    assert "secret_manager_disabled" in policy.blockers
    assert policy.provider_egress_allowed is False


def test_in_memory_test_allowed_only_when_explicitly_allowed() -> None:
    blocked = build_secret_manager_backend_policy(SecretManagerBackend.IN_MEMORY_TEST)
    allowed = build_secret_manager_backend_policy(
        SecretManagerBackend.IN_MEMORY_TEST,
        allow_in_memory_test=True,
    )

    assert "in_memory_test_backend_not_allowed" in blocked.blockers
    assert allowed.implemented is True
    assert allowed.secret_values_exposed is False


def test_future_gcp_not_implemented() -> None:
    policy = build_secret_manager_backend_policy(
        SecretManagerBackend.FUTURE_GCP_MANAGER,
        configured=True,
    )

    assert policy.implemented is False
    assert "secret_manager_not_implemented" in policy.blockers


def test_future_aws_not_implemented() -> None:
    policy = build_secret_manager_backend_policy(
        SecretManagerBackend.FUTURE_AWS_MANAGER,
        configured=True,
    )

    assert policy.implemented is False
    assert "secret_manager_not_implemented" in policy.blockers


def test_future_azure_not_implemented() -> None:
    policy = build_secret_manager_backend_policy(
        SecretManagerBackend.FUTURE_AZURE_VAULT,
        configured=True,
    )

    assert policy.implemented is False
    assert "secret_manager_not_implemented" in policy.blockers


def test_production_cannot_use_in_memory_test() -> None:
    policy = build_secret_manager_backend_policy(
        SecretManagerBackend.IN_MEMORY_TEST,
        environment="production",
        allow_in_memory_test=True,
    )

    assert "production_in_memory_test_backend_not_allowed" in policy.blockers
    assert policy.implemented is False


def test_backends_do_not_enable_provider_egress_or_live_calls() -> None:
    for backend in [SecretManagerBackend.DISABLED, *sorted(FUTURE_SECRET_MANAGER_BACKENDS)]:
        policy = build_secret_manager_backend_policy(backend, configured=True)
        assert policy.provider_egress_allowed is False
        assert policy.live_calls_allowed is False
