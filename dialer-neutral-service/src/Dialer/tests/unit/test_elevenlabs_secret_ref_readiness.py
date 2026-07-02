from __future__ import annotations

from core.domain.providers.elevenlabs_readiness import (
    ElevenLabsProviderMode,
    build_elevenlabs_provider_readiness,
)
from tests.fixtures.synthetic_provider_refs import (
    SAFE_PROVIDER_REF_CONFIG,
    synthetic_test_resolver,
)


def _safe_config() -> dict[str, str]:
    return dict(SAFE_PROVIDER_REF_CONFIG)


def test_readiness_includes_declared_refs_booleans() -> None:
    readiness = build_elevenlabs_provider_readiness(_safe_config())

    assert readiness.api_key_ref_declared is True
    assert readiness.agent_ref_declared is True
    assert readiness.phone_number_ref_declared is True
    assert readiness.webhook_secret_ref_declared is True
    assert readiness.sip_trunk_ref_declared is True


def test_readiness_resolver_mode_disabled_by_default() -> None:
    readiness = build_elevenlabs_provider_readiness(_safe_config())

    assert readiness.resolver_available is False
    assert readiness.resolver_mode == "disabled"
    assert "secret_ref_resolver_disabled" in readiness.blockers


def test_readiness_secret_values_exposed_false() -> None:
    readiness = build_elevenlabs_provider_readiness(
        _safe_config(),
        resolver=synthetic_test_resolver(),
    )

    assert readiness.secret_values_exposed is False


def test_readiness_does_not_include_secret_values() -> None:
    readiness = build_elevenlabs_provider_readiness(
        _safe_config(),
        resolver=synthetic_test_resolver(),
    )
    body_text = str(readiness.to_safe_dict())

    assert "TEST_ONLY" not in body_text
    assert "hyperion/test" not in body_text
    assert "elevenlabs-api-key" not in body_text


def test_readiness_live_ready_false_and_provider_egress_false() -> None:
    readiness = build_elevenlabs_provider_readiness(
        _safe_config(),
        resolver=synthetic_test_resolver(),
    )

    assert readiness.provider_mode == ElevenLabsProviderMode.SANDBOX_CANDIDATE
    assert readiness.sandbox_ready is True
    assert readiness.live_ready is False
    assert readiness.provider_egress_enabled is False

def test_readiness_safe_dict_contains_no_phone_marker() -> None:
    body = build_elevenlabs_provider_readiness(_safe_config()).to_safe_dict()
    body_text = str(body).lower()

    assert "number_ref_declared" in body
    assert "phone" not in body_text
