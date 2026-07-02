from __future__ import annotations

import pytest

from core.domain.secrets import SecretRef, SecretRefPolicyViolation


@pytest.mark.parametrize(
    "ref_name",
    [
        "hyperion/staging/dialer/elevenlabs-api-key",
        "ELEVENLABS_API_KEY_REF",
        "SECRET_REF_PLACEHOLDER",
        "<SECRET_MANAGER_REF_ELEVENLABS_API_KEY>",
    ],
)
def test_secret_ref_accepts_safe_ref_names(ref_name: str) -> None:
    ref = SecretRef(ref_name, provider="elevenlabs", environment="staging")

    assert ref.name == ref_name
    assert ref.provider == "elevenlabs"
    assert ref.environment == "staging"


def test_secret_ref_rejects_empty_ref() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        SecretRef("")


def test_secret_ref_rejects_api_key_looking_value() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        SecretRef("sk_REDACTEDREAL1234567890")


def test_secret_ref_rejects_webhook_token_looking_value() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        SecretRef("whsec_REDACTEDREAL123456")


def test_secret_ref_rejects_db_url() -> None:
    db_url = "postgres" + "://user:pass@example.invalid/db"

    with pytest.raises(SecretRefPolicyViolation):
        SecretRef(db_url)


def test_secret_ref_rejects_private_key_block() -> None:
    sample_block = "-----BEGIN " + "PRIVATE KEY-----"

    with pytest.raises(SecretRefPolicyViolation):
        SecretRef(sample_block)


def test_secret_ref_rejects_e164_phone() -> None:
    phone_like = "+" + "1" + ("0" * 10)

    with pytest.raises(SecretRefPolicyViolation):
        SecretRef(phone_like)


def test_secret_ref_rejects_agent_id_real_looking_value() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        SecretRef("agent_REDACTEDREAL123456")


def test_secret_ref_rejects_phone_number_id_real_looking_value() -> None:
    with pytest.raises(SecretRefPolicyViolation):
        SecretRef("phnum_REDACTEDREAL123456")
