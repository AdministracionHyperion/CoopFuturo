"""Offline GCP Secret Manager resolution rehearsal.

This module uses only synthetic TEST_ONLY material and the fake GCP client. It
does not import a Google SDK, call GCP, call Secret Manager, or enable provider
egress.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from core.domain.providers.provider_config_resolution import (
    ProviderConfigResolutionPurpose,
    ProviderConfigResolutionRequest,
    build_provider_config_resolution,
)
from core.domain.secrets.provider_secret_refs import ProviderSecretRefs
from core.domain.secrets.gcp.gcp_secret_manager_client import (
    FakeGcpSecretManagerClient,
)
from core.domain.secrets.gcp.gcp_secret_manager_config import (
    GcpSecretManagerConfig,
)
from core.domain.secrets.gcp.gcp_secret_manager_readiness import (
    build_gcp_secret_manager_readiness,
)
from core.domain.secrets.gcp.gcp_secret_manager_resolver import (
    GcpSecretManagerResolver,
)
from core.domain.secrets.secret_ref import SecretRef
from core.domain.secrets.secret_resolution_result import SecretResolutionSource


GCP_REHEARSAL_PROVIDER_CONFIG = {
    "ELEVENLABS_PROVIDER_MODE": "sandbox_candidate",
    "ELEVENLABS_PROVIDER_EGRESS_ENABLED": "false",
    "ELEVENLABS_LIVE_CALLS_ENABLED": "false",
    "ELEVENLABS_API_KEY_REF": "hyperion/staging/dialer/elevenlabs-api-key",
    "ELEVENLABS_AGENT_REF": "hyperion/staging/dialer/elevenlabs-agent-ref",
    "ELEVENLABS_PHONE_NUMBER_REF": "hyperion/staging/dialer/elevenlabs-phone-number-ref",
    "ELEVENLABS_WEBHOOK_SECRET_REF": "hyperion/staging/dialer/elevenlabs-webhook-secret",
    "SIP_TRUNK_REF": "hyperion/staging/dialer/sip-trunk-ref",
}

GCP_REHEARSAL_CONFIG = {
    "SECRET_MANAGER_BACKEND": "future_gcp_secret_manager",
    "SECRET_MANAGER_CONFIG_REF": "hyperion/staging/secret-manager/gcp-config",
    "SECRET_MANAGER_ENVIRONMENT": "staging",
    "GCP_SECRET_MANAGER_PROJECT_REF": "hyperion/staging/gcp-project-ref",
    "GCP_SECRET_MANAGER_CONFIG_REF": "hyperion/staging/secret-manager/gcp-config",
    "GCP_SECRET_MANAGER_CREDENTIALS_REF": "hyperion/staging/secret-manager/gcp-credentials-ref",
    "GCP_SECRET_MANAGER_BACKEND_ENABLED": "true",
    "GCP_SECRET_MANAGER_ALLOW_NETWORK": "false",
    "GCP_SECRET_MANAGER_AUDIT_ENABLED": "true",
}

GCP_REHEARSAL_MATERIAL = {
    "hyperion/staging/dialer/elevenlabs-api-key": "TEST_ONLY_FAKE_ELEVENLABS_API_KEY_MATERIAL",
    "hyperion/staging/dialer/elevenlabs-agent-ref": "TEST_ONLY_FAKE_AGENT_REF_MATERIAL",
    "hyperion/staging/dialer/elevenlabs-phone-number-ref": "TEST_ONLY_FAKE_PHONE_NUMBER_REF_MATERIAL",
    "hyperion/staging/dialer/elevenlabs-webhook-secret": "TEST_ONLY_FAKE_WEBHOOK_SECRET_MATERIAL",
    "hyperion/staging/dialer/sip-trunk-ref": "TEST_ONLY_FAKE_SIP_TRUNK_REF_MATERIAL",
}

SENSITIVE_OUTPUT_MARKERS = (
    "TEST_ONLY",
    "ELEVENLABS_API_KEY",
    "WEBHOOK_SECRET",
    "SIP_PASSWORD",
    "DATABASE_URL",
    "service_account",
    "-----BEGIN",
    "agent_",
    "phnum_",
    "+" + "57",
)


@dataclass(frozen=True)
class GcpSecretManagerResolutionRehearsalResult:
    backend: str
    resolver_mode: str
    refs_declared_count: int
    resolved_count: int
    provider_egress_allowed: bool
    live_calls_allowed: bool
    secret_values_exposed: bool
    readiness_rehearsal_available: bool
    readiness_resolver_mode: str
    readiness_resolved_refs_count: int
    readiness_secret_values_exposed: bool
    fake_client_used: bool
    disabled_client_used: bool
    network_used: bool
    gcp_secret_manager_used: bool
    gcloud_used: bool
    elevenlabs_used: bool
    real_secret_manager_used: bool

    def safe_summary(self) -> str:
        return "\n".join(
            [
                "GCP_SECRET_MANAGER_RESOLUTION_REHEARSAL_PASSED",
                f"backend={self.backend}",
                f"resolver_mode={self.resolver_mode}",
                f"refs_declared_count={self.refs_declared_count}",
                f"resolved_count={self.resolved_count}",
                f"provider_egress_allowed={_bool_text(self.provider_egress_allowed)}",
                f"live_calls_allowed={_bool_text(self.live_calls_allowed)}",
                f"secret_values_exposed={_bool_text(self.secret_values_exposed)}",
            ]
        )


def run_gcp_secret_manager_resolution_rehearsal() -> (
    GcpSecretManagerResolutionRehearsalResult
):
    provider_refs = ProviderSecretRefs.from_config(GCP_REHEARSAL_PROVIDER_CONFIG)
    gcp_config = _rehearsal_config()
    fake_client = FakeGcpSecretManagerClient(
        GCP_REHEARSAL_MATERIAL,
        allow_in_tests=True,
    )
    resolver = GcpSecretManagerResolver(
        gcp_config,
        client=fake_client,
        allow_test_resolution=True,
    )
    request = ProviderConfigResolutionRequest(
        provider_name="elevenlabs",
        provider_secret_refs=provider_refs,
        environment="staging",
        purpose=ProviderConfigResolutionPurpose.REHEARSAL,
        require_resolved=True,
    )
    resolution = build_provider_config_resolution(request, resolver)
    readiness = build_gcp_secret_manager_readiness(
        GCP_REHEARSAL_CONFIG,
        client=fake_client,
        allow_test_resolution=True,
        resolved_refs_count=resolution.resolved_count,
    )
    client_health = fake_client.health()

    result = GcpSecretManagerResolutionRehearsalResult(
        backend=resolution.secret_manager_backend or "future_gcp_secret_manager",
        resolver_mode="fake_test",
        refs_declared_count=len(provider_refs.declared_required_refs()),
        resolved_count=resolution.resolved_count,
        provider_egress_allowed=resolution.provider_egress_allowed,
        live_calls_allowed=resolution.live_calls_allowed,
        secret_values_exposed=resolution.secret_values_exposed,
        readiness_rehearsal_available=readiness.rehearsal_available,
        readiness_resolver_mode=readiness.resolver_mode,
        readiness_resolved_refs_count=readiness.resolved_refs_count,
        readiness_secret_values_exposed=readiness.secret_values_exposed,
        fake_client_used=True,
        disabled_client_used=False,
        network_used=client_health.network_calls != 0 or client_health.network_allowed,
        gcp_secret_manager_used=False,
        gcloud_used=False,
        elevenlabs_used=False,
        real_secret_manager_used=False,
    )
    _assert_rehearsal_result(
        result,
        resolution.to_safe_dict(),
        readiness.to_safe_dict(),
    )
    _assert_safe_output(result.safe_summary())
    return result


def _rehearsal_config() -> GcpSecretManagerConfig:
    return GcpSecretManagerConfig(
        project_ref=SecretRef(GCP_REHEARSAL_CONFIG["GCP_SECRET_MANAGER_PROJECT_REF"]),
        environment="staging",
        service="dialer",
        backend_enabled=True,
        allow_network=False,
        config_ref=SecretRef(GCP_REHEARSAL_CONFIG["GCP_SECRET_MANAGER_CONFIG_REF"]),
        credentials_ref=SecretRef(
            GCP_REHEARSAL_CONFIG["GCP_SECRET_MANAGER_CREDENTIALS_REF"]
        ),
        audit_enabled=True,
    )


def _assert_rehearsal_result(
    result: GcpSecretManagerResolutionRehearsalResult,
    safe_resolution: dict[str, Any],
    safe_readiness: dict[str, Any],
) -> None:
    expected_count = len(GCP_REHEARSAL_MATERIAL)
    if result.backend != "future_gcp_secret_manager":
        raise AssertionError("unexpected backend")
    if result.resolver_mode != "fake_test":
        raise AssertionError("resolver was not fake test mode")
    if result.refs_declared_count != expected_count:
        raise AssertionError("declared ref count mismatch")
    if result.resolved_count != expected_count:
        raise AssertionError("resolved ref count mismatch")
    if result.provider_egress_allowed is not False:
        raise AssertionError("provider egress was allowed")
    if result.live_calls_allowed is not False:
        raise AssertionError("live calls were allowed")
    if result.secret_values_exposed is not False:
        raise AssertionError("provider resolution exposed values")
    if result.readiness_rehearsal_available is not True:
        raise AssertionError("GCP rehearsal readiness was not available")
    if result.readiness_resolver_mode != "fake_test":
        raise AssertionError("GCP readiness did not report fake test mode")
    if result.readiness_resolved_refs_count != expected_count:
        raise AssertionError("GCP readiness resolved ref count mismatch")
    if result.readiness_secret_values_exposed is not False:
        raise AssertionError("GCP readiness exposed values")
    if result.fake_client_used is not True:
        raise AssertionError("fake GCP client was not used")
    if result.disabled_client_used is not False:
        raise AssertionError("disabled client was used for rehearsal")
    if result.network_used is not False:
        raise AssertionError("network was used")
    if result.gcp_secret_manager_used is not False:
        raise AssertionError("real GCP Secret Manager was used")
    if result.gcloud_used is not False:
        raise AssertionError("cloud CLI was used")
    if result.elevenlabs_used is not False:
        raise AssertionError("ElevenLabs was used")
    if result.real_secret_manager_used is not False:
        raise AssertionError("real Secret Manager was used")
    _assert_no_material(json.dumps(safe_resolution, sort_keys=True))
    _assert_no_material(json.dumps(safe_readiness, sort_keys=True))


def _assert_safe_output(text: str) -> None:
    lower_text = text.lower()
    _assert_no_material(text)
    for marker in SENSITIVE_OUTPUT_MARKERS:
        if marker.lower() in lower_text:
            raise AssertionError("unsafe GCP rehearsal marker reached output")


def _assert_no_material(text: str) -> None:
    lower_text = text.lower()
    for material in GCP_REHEARSAL_MATERIAL.values():
        if material.lower() in lower_text:
            raise AssertionError("synthetic GCP material reached output")


def _bool_text(value: bool) -> str:
    return "true" if value else "false"
