from __future__ import annotations

import pytest

from core.domain.secrets import ProviderConfigRef, ProviderSecretRefs
from core.domain.secrets.secret_ref_policy import SecretRefPolicyViolation


def _safe_config() -> dict[str, str]:
    return {
        "ELEVENLABS_API_KEY_REF": "hyperion/staging/dialer/elevenlabs-api-key",
        "ELEVENLABS_AGENT_REF": "hyperion/staging/dialer/elevenlabs-agent",
        "ELEVENLABS_PHONE_NUMBER_REF": "hyperion/staging/dialer/elevenlabs-number",
        "ELEVENLABS_WEBHOOK_SECRET_REF": "hyperion/staging/dialer/elevenlabs-webhook",
        "ELEVENLABS_WORKSPACE_REF": "hyperion/staging/dialer/elevenlabs-workspace",
        "SIP_TRUNK_REF": "hyperion/staging/dialer/sip-trunk",
        "SIP_PROVIDER_CONFIG_REF": "hyperion/staging/dialer/sip-provider-config",
    }


def test_provider_secret_refs_accepts_refs() -> None:
    refs = ProviderSecretRefs.from_config(_safe_config())

    assert refs.api_key_ref_declared is True
    assert refs.agent_ref_declared is True
    assert refs.phone_number_ref_declared is True
    assert refs.webhook_secret_ref_declared is True
    assert refs.sip_trunk_ref_declared is True
    assert refs.sip_provider_config_ref_declared is True


def test_provider_secret_refs_rejects_real_values() -> None:
    config = _safe_config()
    config["ELEVENLABS_AGENT_REF"] = "agent_REDACTEDREAL123456"

    with pytest.raises(SecretRefPolicyViolation):
        ProviderSecretRefs.from_config(config)


def test_missing_required_refs_produces_blockers() -> None:
    refs = ProviderSecretRefs.from_config({"ELEVENLABS_API_KEY_REF": "safe-ref"})

    assert refs.missing_required_blockers() == [
        "missing_elevenlabs_agent_ref",
        "missing_elevenlabs_phone_number_ref",
        "missing_elevenlabs_webhook_secret_ref",
        "missing_sip_trunk_ref",
    ]


def test_provider_config_ref_safe_dict_exposes_only_presence() -> None:
    config_ref = ProviderConfigRef.elevenlabs_from_config(_safe_config())
    safe = config_ref.to_safe_dict()
    rendered = str(safe)

    assert safe["provider_name"] == "elevenlabs"
    assert safe["api_key_ref_declared"] is True
    assert "hyperion/staging" not in rendered
    assert "elevenlabs-api-key" not in rendered
