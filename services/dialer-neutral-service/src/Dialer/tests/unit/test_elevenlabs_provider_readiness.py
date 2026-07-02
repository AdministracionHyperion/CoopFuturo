from __future__ import annotations

from core.domain.providers.elevenlabs_readiness import (
    ElevenLabsProviderMode,
    build_elevenlabs_provider_readiness,
)
from core.domain.secrets import InMemoryTestSecretRefResolver


def _safe_sandbox_config() -> dict[str, str]:
    return {
        "ELEVENLABS_PROVIDER_MODE": "sandbox_candidate",
        "ELEVENLABS_PROVIDER_EGRESS_ENABLED": "false",
        "ELEVENLABS_LIVE_CALLS_ENABLED": "false",
        "ELEVENLABS_API_KEY_REF": "<SECRET_MANAGER_REF_ELEVENLABS_API_KEY>",
        "ELEVENLABS_AGENT_REF": "<SECRET_MANAGER_REF_ELEVENLABS_AGENT>",
        "ELEVENLABS_PHONE_NUMBER_REF": "<SECRET_MANAGER_REF_ELEVENLABS_PHONE_NUMBER>",
        "ELEVENLABS_WEBHOOK_SECRET_REF": "<SECRET_MANAGER_REF_ELEVENLABS_WEBHOOK_SECRET>",
        "SIP_TRUNK_REF": "<SECRET_MANAGER_REF_SIP_TRUNK>",
    }


def _test_resolver() -> InMemoryTestSecretRefResolver:
    return InMemoryTestSecretRefResolver(
        {
            "<SECRET_MANAGER_REF_ELEVENLABS_API_KEY>": "TEST_ONLY_SYNTHETIC_A",
            "<SECRET_MANAGER_REF_ELEVENLABS_AGENT>": "TEST_ONLY_SYNTHETIC_B",
            "<SECRET_MANAGER_REF_ELEVENLABS_PHONE_NUMBER>": "TEST_ONLY_SYNTHETIC_C",
            "<SECRET_MANAGER_REF_ELEVENLABS_WEBHOOK_SECRET>": "TEST_ONLY_SYNTHETIC_D",
            "<SECRET_MANAGER_REF_SIP_TRUNK>": "TEST_ONLY_SYNTHETIC_E",
        },
        allow_in_tests=True,
    )


def test_default_readiness_provider_mode_disabled() -> None:
    readiness = build_elevenlabs_provider_readiness({})

    assert readiness.provider_name == "elevenlabs"
    assert readiness.provider_mode == ElevenLabsProviderMode.DISABLED
    assert "provider_mode_disabled" in readiness.blockers


def test_default_provider_egress_enabled_false() -> None:
    readiness = build_elevenlabs_provider_readiness({})

    assert readiness.provider_egress_enabled is False


def test_default_live_calls_enabled_false() -> None:
    readiness = build_elevenlabs_provider_readiness({})

    assert readiness.live_calls_enabled is False
    assert readiness.live_ready is False


def test_provider_egress_true_produces_blocker() -> None:
    readiness = build_elevenlabs_provider_readiness(
        {"ELEVENLABS_PROVIDER_EGRESS_ENABLED": "true"}
    )

    assert readiness.provider_egress_enabled is False
    assert "provider_egress_requested_but_disabled_in_sanitized" in readiness.blockers


def test_live_calls_true_produces_blocker() -> None:
    readiness = build_elevenlabs_provider_readiness(
        {"ELEVENLABS_LIVE_CALLS_ENABLED": "true"}
    )

    assert readiness.live_calls_enabled is False
    assert "live_calls_requested_but_disabled_in_sanitized" in readiness.blockers


def test_sandbox_candidate_missing_refs_produces_blockers() -> None:
    readiness = build_elevenlabs_provider_readiness(
        {"ELEVENLABS_PROVIDER_MODE": "sandbox_candidate"}
    )

    assert readiness.provider_mode == ElevenLabsProviderMode.SANDBOX_CANDIDATE
    assert readiness.sandbox_ready is False
    assert "missing_elevenlabs_api_key_ref" in readiness.blockers
    assert "missing_elevenlabs_agent_ref" in readiness.blockers
    assert "missing_elevenlabs_phone_number_ref" in readiness.blockers
    assert "missing_elevenlabs_webhook_secret_ref" in readiness.blockers
    assert "missing_sip_trunk_ref" in readiness.blockers


def test_sandbox_candidate_with_refs_and_test_resolver_can_be_candidate() -> None:
    readiness = build_elevenlabs_provider_readiness(
        _safe_sandbox_config(),
        resolver=_test_resolver(),
    )

    assert readiness.provider_mode == ElevenLabsProviderMode.SANDBOX_CANDIDATE
    assert readiness.sandbox_ready is True
    assert readiness.provider_egress_enabled is False
    assert readiness.live_ready is False


def test_readiness_response_contains_no_secret_values() -> None:
    readiness = build_elevenlabs_provider_readiness(_safe_sandbox_config())
    body_text = str(readiness.to_safe_dict())

    assert "SECRET_MANAGER_REF" not in body_text
    assert "sk_" not in body_text
    assert ("WEBHOOK" + "_SECRET=") not in body_text
    assert "SIP_PASSWORD" not in body_text


def test_readiness_response_contains_no_real_provider_ids() -> None:
    readiness = build_elevenlabs_provider_readiness(
        {"ELEVENLABS_AGENT_REF": "agent_REDACTEDREAL123456"}
    )
    body_text = str(readiness.to_safe_dict())

    assert "agent_REDACTEDREAL123456" not in body_text
    assert "phnum_REDACTEDREAL123456" not in body_text
    assert readiness.blockers == ["invalid_elevenlabs_config_policy"]


def test_readiness_safe_dict_uses_neutral_ref_key_names() -> None:
    body = build_elevenlabs_provider_readiness(_safe_sandbox_config()).to_safe_dict()
    body_text = str(body).lower()

    assert "number_ref_declared" in body
    assert "phone" not in body_text
    assert "phone_number_id" not in body_text
