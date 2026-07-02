from __future__ import annotations

import pytest

from core.domain.providers.elevenlabs_config_policy import (
    ALLOWED_ELEVENLABS_CONFIG_FIELDS,
    ElevenLabsConfigPolicyViolation,
    validate_elevenlabs_config_policy,
)


def _safe_refs() -> dict[str, str]:
    return {
        "ELEVENLABS_API_KEY_REF": "<SECRET_MANAGER_REF_ELEVENLABS_API_KEY>",
        "ELEVENLABS_AGENT_REF": "<SECRET_MANAGER_REF_ELEVENLABS_AGENT>",
        "ELEVENLABS_PHONE_NUMBER_REF": "<SECRET_MANAGER_REF_ELEVENLABS_PHONE_NUMBER>",
        "ELEVENLABS_WEBHOOK_SECRET_REF": "<SECRET_MANAGER_REF_ELEVENLABS_WEBHOOK_SECRET>",
        "ELEVENLABS_WORKSPACE_REF": "<SECRET_MANAGER_REF_ELEVENLABS_WORKSPACE>",
        "SIP_TRUNK_REF": "<SECRET_MANAGER_REF_SIP_TRUNK>",
        "SIP_PROVIDER_CONFIG_REF": "<SECRET_MANAGER_REF_SIP_PROVIDER_CONFIG>",
    }


def test_accepts_placeholder_refs() -> None:
    policy = validate_elevenlabs_config_policy(
        {
            **_safe_refs(),
            "ELEVENLABS_PROVIDER_MODE": "sandbox_candidate",
            "ELEVENLABS_PROVIDER_EGRESS_ENABLED": "false",
            "ELEVENLABS_LIVE_CALLS_ENABLED": "false",
        },
        strict_keys=True,
    )

    assert set(ALLOWED_ELEVENLABS_CONFIG_FIELDS) >= set(_safe_refs())
    assert policy.provider_mode == "sandbox_candidate"
    assert policy.api_key_ref_present is True
    assert policy.agent_ref_present is True
    assert policy.phone_number_ref_present is True
    assert policy.provider_egress_enabled is False
    assert policy.live_calls_enabled is False


def test_rejects_api_key_real_looking_value_in_ref() -> None:
    with pytest.raises(ElevenLabsConfigPolicyViolation):
        validate_elevenlabs_config_policy(
            {"ELEVENLABS_API_KEY_REF": "sk_REDACTEDREAL1234567890"}
        )


def test_rejects_raw_api_key_field_even_when_not_a_ref() -> None:
    with pytest.raises(ElevenLabsConfigPolicyViolation):
        validate_elevenlabs_config_policy(
            {"ELEVENLABS_API_KEY": "sk_REDACTEDREAL1234567890"}
        )


def test_rejects_agent_id_real_looking_value() -> None:
    with pytest.raises(ElevenLabsConfigPolicyViolation):
        validate_elevenlabs_config_policy(
            {"ELEVENLABS_AGENT_REF": "agent_REDACTEDREAL123456"}
        )


def test_rejects_phone_number_id_real_looking_value() -> None:
    with pytest.raises(ElevenLabsConfigPolicyViolation):
        validate_elevenlabs_config_policy(
            {"ELEVENLABS_PHONE_NUMBER_REF": "phnum_REDACTEDREAL123456"}
        )


def test_rejects_e164_phone_value() -> None:
    phone_like = "+" + "1" + ("0" * 10)

    with pytest.raises(ElevenLabsConfigPolicyViolation):
        validate_elevenlabs_config_policy(
            {"ELEVENLABS_PHONE_NUMBER_REF": phone_like}
        )


def test_rejects_webhook_secret_real_looking_value() -> None:
    with pytest.raises(ElevenLabsConfigPolicyViolation):
        validate_elevenlabs_config_policy(
            {"ELEVENLABS_WEBHOOK_SECRET_REF": "whsec_REDACTEDREAL123456"}
        )


def test_default_mode_and_flags_are_disabled() -> None:
    policy = validate_elevenlabs_config_policy({})

    assert policy.provider_mode == "disabled"
    assert policy.provider_egress_enabled is False
    assert policy.live_calls_enabled is False


def test_future_live_is_blocked_in_sanitized_repo() -> None:
    policy = validate_elevenlabs_config_policy(
        {"ELEVENLABS_PROVIDER_MODE": "future_live"}
    )

    assert policy.provider_mode == "future_live"
    assert "future_live_blocked_in_sanitized" in policy.blockers
    assert policy.provider_egress_enabled is False
    assert policy.live_calls_enabled is False
