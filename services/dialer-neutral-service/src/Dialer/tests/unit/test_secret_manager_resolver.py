from __future__ import annotations

import pytest

from core.domain.secrets import (
    DisabledSecretManagerResolver,
    FutureSecretManagerResolver,
    InMemoryTestSecretManagerResolver,
    SecretManagerBackend,
    SecretRef,
    SecretResolutionSource,
)
from core.domain.secrets.secret_ref_policy import SecretRefPolicyViolation


def test_disabled_resolver_cannot_resolve() -> None:
    resolver = DisabledSecretManagerResolver()
    ref = SecretRef("hyperion/test/dialer/provider-key")

    assert resolver.can_resolve(ref) is False
    assert resolver.health().available is False


def test_disabled_resolver_never_returns_value() -> None:
    resolver = DisabledSecretManagerResolver()
    result = resolver.resolve(SecretRef("hyperion/test/dialer/provider-key"))

    assert result.is_resolved is False
    assert result.get_secret_material_for_internal_use_only() is None
    assert "secret_manager_disabled" in resolver.health().blockers


def test_future_resolver_returns_not_implemented() -> None:
    resolver = FutureSecretManagerResolver(
        SecretManagerBackend.FUTURE_GCP_MANAGER,
        config_refs={"config": "hyperion/test/secret-manager/config"},
    )
    result = resolver.resolve(SecretRef("hyperion/test/dialer/provider-key"))

    assert result.is_resolved is False
    assert result.source == SecretResolutionSource.FUTURE_MANAGER
    assert "secret_manager_not_implemented" in resolver.health().blockers


def test_future_resolver_does_not_call_network() -> None:
    resolver = FutureSecretManagerResolver(
        SecretManagerBackend.FUTURE_AWS_MANAGER,
        config_refs={"config": "hyperion/test/secret-manager/config"},
    )

    assert resolver.can_resolve(SecretRef("hyperion/test/dialer/provider-key")) is False
    assert resolver.health().available is False


def test_in_memory_test_resolver_redacts_values() -> None:
    resolver = InMemoryTestSecretManagerResolver(
        {"hyperion/test/dialer/provider-key": "TEST_ONLY_PROVIDER_ALIAS"},
        allow_in_tests=True,
    )
    result = resolver.resolve(SecretRef("hyperion/test/dialer/provider-key"))
    rendered = repr(resolver) + repr(result) + str(resolver.describe(SecretRef("hyperion/test/dialer/provider-key")))

    assert result.is_resolved is True
    assert "TEST_ONLY_PROVIDER_ALIAS" not in rendered
    assert resolver.health().secret_values_exposed is False


def test_in_memory_test_resolver_rejects_real_looking_values() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        InMemoryTestSecretManagerResolver(
            {"hyperion/test/dialer/provider-key": "TEST_ONLY_agent_REDACTEDREAL123456"},
            allow_in_tests=True,
        )


def test_health_never_exposes_values() -> None:
    resolver = InMemoryTestSecretManagerResolver(
        {"hyperion/test/dialer/provider-key": "TEST_ONLY_PROVIDER_ALIAS"},
        allow_in_tests=True,
    )

    assert "TEST_ONLY_PROVIDER_ALIAS" not in str(resolver.health().to_safe_dict())
