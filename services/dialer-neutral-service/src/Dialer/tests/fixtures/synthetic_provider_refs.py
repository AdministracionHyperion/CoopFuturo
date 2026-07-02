"""Synthetic provider refs for H12 rehearsals and tests."""

from __future__ import annotations

from core.domain.secrets import InMemoryTestSecretRefResolver, ProviderSecretRefs


SAFE_PROVIDER_REF_CONFIG = {
    "ELEVENLABS_PROVIDER_MODE": "sandbox_candidate",
    "ELEVENLABS_PROVIDER_EGRESS_ENABLED": "false",
    "ELEVENLABS_LIVE_CALLS_ENABLED": "false",
    "ELEVENLABS_API_KEY_REF": "hyperion/test/dialer/elevenlabs-api-key",
    "ELEVENLABS_AGENT_REF": "hyperion/test/dialer/elevenlabs-agent",
    "ELEVENLABS_PHONE_NUMBER_REF": "hyperion/test/dialer/elevenlabs-number",
    "ELEVENLABS_WEBHOOK_SECRET_REF": "hyperion/test/dialer/elevenlabs-webhook",
    "ELEVENLABS_WORKSPACE_REF": "hyperion/test/dialer/elevenlabs-workspace",
    "SIP_TRUNK_REF": "hyperion/test/dialer/sip-trunk",
    "SIP_PROVIDER_CONFIG_REF": "hyperion/test/dialer/sip-config",
}

SAFE_PROVIDER_MATERIAL = {
    "hyperion/test/dialer/elevenlabs-api-key": "TEST_ONLY_PROVIDER_KEY_ALPHA",
    "hyperion/test/dialer/elevenlabs-agent": "TEST_ONLY_PROVIDER_AGENT_ALIAS",
    "hyperion/test/dialer/elevenlabs-number": "TEST_ONLY_PROVIDER_NUMBER_ALIAS",
    "hyperion/test/dialer/elevenlabs-webhook": "TEST_ONLY_PROVIDER_WEBHOOK_ALIAS",
    "hyperion/test/dialer/elevenlabs-workspace": "TEST_ONLY_WORKSPACE_ALIAS",
    "hyperion/test/dialer/sip-trunk": "TEST_ONLY_SIP_TRUNK_ALIAS",
    "hyperion/test/dialer/sip-config": "TEST_ONLY_SIP_CONFIG_ALIAS",
}


def synthetic_provider_refs() -> ProviderSecretRefs:
    return ProviderSecretRefs.from_config(SAFE_PROVIDER_REF_CONFIG)


def synthetic_test_resolver() -> InMemoryTestSecretRefResolver:
    return InMemoryTestSecretRefResolver(
        SAFE_PROVIDER_MATERIAL,
        allow_in_tests=True,
    )


def synthetic_material_values() -> tuple[str, ...]:
    return tuple(SAFE_PROVIDER_MATERIAL.values())


def synthetic_ref_names() -> tuple[str, ...]:
    return tuple(SAFE_PROVIDER_MATERIAL.keys())
