from __future__ import annotations

import pytest

from core.domain.secrets import (
    SecretManagerBackend,
    SecretManagerConfigPolicyViolation,
    validate_secret_manager_config_policy,
)


def test_accepts_disabled() -> None:
    policy = validate_secret_manager_config_policy({})

    assert policy.backend == SecretManagerBackend.DISABLED
    assert "secret_manager_disabled" in policy.blockers


def test_accepts_future_backend_with_config_ref_placeholder() -> None:
    policy = validate_secret_manager_config_policy(
        {
            "SECRET_MANAGER_BACKEND": "future_gcp_secret_manager",
            "SECRET_MANAGER_CONFIG_REF": "hyperion/test/secret-manager/config",
            "SECRET_MANAGER_ENVIRONMENT": "staging",
        },
        strict_keys=True,
    )

    assert policy.backend == SecretManagerBackend.FUTURE_GCP_MANAGER
    assert policy.config_ref_present is True
    assert "secret_manager_not_implemented" in policy.blockers


def test_rejects_real_credential_like_config() -> None:
    with pytest.raises(SecretManagerConfigPolicyViolation):
        validate_secret_manager_config_policy(
            {"SECRET_MANAGER_API_KEY": "sk_REDACTEDREAL1234567890"}
        )


def test_rejects_private_key_block() -> None:
    sample_block = "-----BEGIN " + "PRIVATE KEY-----"

    with pytest.raises(SecretManagerConfigPolicyViolation):
        validate_secret_manager_config_policy({"SECRET_MANAGER_CONFIG_REF": sample_block})


def test_rejects_token_assignment() -> None:
    with pytest.raises(SecretManagerConfigPolicyViolation):
        validate_secret_manager_config_policy(
            {"SECRET_MANAGER_TOKEN": "ghp_REDACTEDREAL1234567890"}
        )


def test_rejects_url_with_credentials() -> None:
    credential_url = "https://user:pass@example.invalid/config"

    with pytest.raises(SecretManagerConfigPolicyViolation):
        validate_secret_manager_config_policy(
            {"SECRET_MANAGER_CONFIG_REF": credential_url}
        )


def test_production_future_backend_not_implemented() -> None:
    policy = validate_secret_manager_config_policy(
        {
            "SECRET_MANAGER_BACKEND": "future_aws_secrets_manager",
            "SECRET_MANAGER_CONFIG_REF": "hyperion/prod/secret-manager/config",
            "SECRET_MANAGER_ENVIRONMENT": "production",
        }
    )

    assert policy.backend == SecretManagerBackend.FUTURE_AWS_MANAGER
    assert "secret_manager_not_implemented" in policy.blockers
