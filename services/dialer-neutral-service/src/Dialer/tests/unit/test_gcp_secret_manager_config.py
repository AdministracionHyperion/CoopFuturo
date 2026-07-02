from __future__ import annotations

import pytest

from core.domain.secrets import (
    GcpSecretManagerConfig,
    GcpSecretManagerConfigPolicyViolation,
    validate_gcp_secret_manager_config,
)


def test_default_disabled() -> None:
    config = validate_gcp_secret_manager_config({})

    assert isinstance(config, GcpSecretManagerConfig)
    assert config.backend_enabled is False
    assert config.allow_network is False
    assert config.configured is False


def test_accepts_placeholder_refs() -> None:
    config = validate_gcp_secret_manager_config(
        {
            "SECRET_MANAGER_BACKEND": "future_gcp_secret_manager",
            "SECRET_MANAGER_CONFIG_REF": "hyperion/test/secret-manager/config",
            "GCP_SECRET_MANAGER_PROJECT_REF": "hyperion/test/gcp-project",
            "GCP_SECRET_MANAGER_CONFIG_REF": "hyperion/test/gcp-config",
            "GCP_SECRET_MANAGER_CREDENTIALS_REF": "hyperion/test/gcp-credentials",
            "GCP_SECRET_MANAGER_AUDIT_ENABLED": "true",
        }
    )

    assert config.configured is True
    assert config.audit_enabled is True
    assert config.to_safe_dict()["project_ref_present"] is True


def test_rejects_service_account_json() -> None:
    payload = '{"type": "service_account", "client_email": "redacted@example.invalid"}'

    with pytest.raises(GcpSecretManagerConfigPolicyViolation):
        validate_gcp_secret_manager_config({"GCP_SERVICE_ACCOUNT_JSON": payload})


def test_rejects_private_key_block() -> None:
    marker = "-----" + "BEGIN " + "PRIVATE KEY" + "-----"

    with pytest.raises(GcpSecretManagerConfigPolicyViolation):
        validate_gcp_secret_manager_config({"GCP_SECRET_MANAGER_CONFIG_REF": marker})


def test_rejects_real_credential_like_value() -> None:
    with pytest.raises(GcpSecretManagerConfigPolicyViolation):
        validate_gcp_secret_manager_config(
            {"GCP_SECRET_MANAGER_CONFIG_REF": "ya29_REDACTEDREAL1234567890"}
        )


def test_rejects_application_credentials_sensitive_path() -> None:
    with pytest.raises(GcpSecretManagerConfigPolicyViolation):
        validate_gcp_secret_manager_config(
            {"GOOGLE_APPLICATION_CREDENTIALS": "C:/safe/redacted-key.json"}
        )


def test_rejects_google_cloud_private_key_field() -> None:
    with pytest.raises(GcpSecretManagerConfigPolicyViolation):
        validate_gcp_secret_manager_config({"GOOGLE_CLOUD_PRIVATE_KEY": "REDACTED"})


def test_network_true_blocked() -> None:
    with pytest.raises(GcpSecretManagerConfigPolicyViolation):
        validate_gcp_secret_manager_config({"GCP_SECRET_MANAGER_ALLOW_NETWORK": "true"})


def test_production_ready_false() -> None:
    with pytest.raises(GcpSecretManagerConfigPolicyViolation):
        validate_gcp_secret_manager_config(
            {
                "GCP_SECRET_MANAGER_ENVIRONMENT": "production",
                "GCP_SECRET_MANAGER_BACKEND_ENABLED": "true",
            },
            allow_test_backend=True,
        )


def test_rejects_real_project_id_instead_of_ref() -> None:
    with pytest.raises(GcpSecretManagerConfigPolicyViolation):
        validate_gcp_secret_manager_config(
            {"GCP_SECRET_MANAGER_PROJECT_REF": "hyperion-prod-12345"}
        )
