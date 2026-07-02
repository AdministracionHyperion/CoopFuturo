from __future__ import annotations

import pytest

from core.domain.secrets import (
    DisabledSecretRefResolver,
    InMemoryTestSecretRefResolver,
    SecretRef,
    SecretResolutionResult,
    SecretResolutionSource,
)
from core.domain.secrets.secret_ref_policy import SecretRefPolicyViolation


def test_disabled_secret_ref_resolver_cannot_resolve() -> None:
    resolver = DisabledSecretRefResolver()
    ref = SecretRef("hyperion/staging/dialer/provider-api-key")

    assert resolver.can_resolve(ref) is False


def test_disabled_secret_ref_resolver_never_returns_value() -> None:
    resolver = DisabledSecretRefResolver()
    result = resolver.resolve(SecretRef("hyperion/staging/dialer/provider-api-key"))

    assert result.is_resolved is False
    assert result.is_available is False
    assert result.source == SecretResolutionSource.DISABLED
    assert result.get_secret_material_for_internal_use_only() is None


def test_in_memory_test_secret_ref_resolver_requires_test_flag() -> None:
    with pytest.raises(RuntimeError):
        InMemoryTestSecretRefResolver({"safe-test-ref": "TEST_ONLY_SYNTHETIC"})


def test_in_memory_test_secret_ref_resolver_resolves_only_in_tests() -> None:
    resolver = InMemoryTestSecretRefResolver(
        {"safe-test-ref": "TEST_ONLY_SYNTHETIC"},
        allow_in_tests=True,
    )
    ref = SecretRef("safe-test-ref")
    result = resolver.resolve(ref)

    assert resolver.can_resolve(ref) is True
    assert result.is_resolved is True
    assert result.is_available is True
    assert result.source == SecretResolutionSource.IN_MEMORY_TEST
    assert result.get_secret_material_for_internal_use_only() == "TEST_ONLY_SYNTHETIC"


def test_resolver_repr_and_describe_redact_values() -> None:
    resolver = InMemoryTestSecretRefResolver(
        {"safe-test-ref": "TEST_ONLY_SYNTHETIC"},
        allow_in_tests=True,
    )
    description = resolver.describe(SecretRef("safe-test-ref"))
    rendered = f"{resolver!r} {description!r}"

    assert "TEST_ONLY_SYNTHETIC" not in rendered
    assert description["redacted_fingerprint"]


def test_in_memory_test_resolver_rejects_unmarked_material() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        InMemoryTestSecretRefResolver(
            {"safe-test-ref": "synthetic-material"},
            allow_in_tests=True,
        )


def test_in_memory_test_resolver_rejects_api_key_looking_value() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        InMemoryTestSecretRefResolver(
            {"safe-test-ref": "TEST_ONLY_sk_REDACTEDREAL1234567890"},
            allow_in_tests=True,
        )


def test_in_memory_test_resolver_rejects_real_looking_agent_id() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        InMemoryTestSecretRefResolver(
            {"safe-test-ref": "TEST_ONLY_agent_REDACTEDREAL123456"},
            allow_in_tests=True,
        )


def test_in_memory_test_resolver_rejects_real_looking_number_id() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        InMemoryTestSecretRefResolver(
            {"safe-test-ref": "TEST_ONLY_phnum_REDACTEDREAL123456"},
            allow_in_tests=True,
        )


def test_in_memory_test_resolver_rejects_e164() -> None:
    phone_like = "TEST_ONLY_" + "+" + "1" + ("0" * 10)

    with pytest.raises(SecretRefPolicyViolation):
        InMemoryTestSecretRefResolver(
            {"safe-test-ref": phone_like},
            allow_in_tests=True,
        )


def test_secret_resolution_result_repr_does_not_leak_value() -> None:
    result = SecretResolutionResult.resolved_for_internal_use_only(
        "safe-test-ref",
        "TEST_ONLY_SYNTHETIC",
        source=SecretResolutionSource.IN_MEMORY_TEST,
    )

    assert "TEST_ONLY_SYNTHETIC" not in repr(result)
    assert "TEST_ONLY_SYNTHETIC" not in str(result.to_safe_dict())
    assert result.to_safe_dict()["redacted_fingerprint"]
