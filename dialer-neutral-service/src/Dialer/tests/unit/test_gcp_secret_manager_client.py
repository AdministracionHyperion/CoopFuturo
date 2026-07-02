from __future__ import annotations

import pytest

from core.domain.secrets import (
    DisabledGcpSecretManagerClient,
    FakeGcpSecretManagerClient,
    SecretRef,
)
from core.domain.secrets.secret_ref_policy import SecretRefPolicyViolation


def test_disabled_client_never_resolves() -> None:
    client = DisabledGcpSecretManagerClient()
    ref = SecretRef("hyperion/test/gcp/ref")

    assert client.health().can_access is False
    assert client.describe_secret(ref).is_resolved is False


def test_disabled_client_never_returns_value() -> None:
    client = DisabledGcpSecretManagerClient()
    result = client.access_secret(SecretRef("hyperion/test/gcp/ref"))

    assert result.is_available is False
    assert result.get_secret_material_for_internal_use_only() is None


def test_disabled_client_never_calls_network() -> None:
    client = DisabledGcpSecretManagerClient()

    assert client.health().network_allowed is False
    assert client.health().network_calls == 0


def test_fake_client_only_accepts_test_only() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        FakeGcpSecretManagerClient(
            {"hyperion/test/gcp/ref": "PROVIDER_ALIAS"},
            allow_in_tests=True,
        )


def test_fake_client_rejects_real_looking_values() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        FakeGcpSecretManagerClient(
            {"hyperion/test/gcp/ref": "TEST_ONLY_agent_REDACTEDREAL123456"},
            allow_in_tests=True,
        )


def test_fake_client_output_redacted() -> None:
    material = "TEST_ONLY_GCP_ALIAS"
    client = FakeGcpSecretManagerClient(
        {"hyperion/test/gcp/ref": material},
        allow_in_tests=True,
    )
    ref = SecretRef("hyperion/test/gcp/ref")
    result = client.access_secret(ref)
    rendered = repr(client) + repr(result) + str(client.describe_secret(ref))

    assert result.is_resolved is True
    assert material not in rendered
    assert client.health().network_calls == 0
