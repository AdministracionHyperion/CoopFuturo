from __future__ import annotations

from core.domain.runtime_readiness import build_internal_endpoint_readiness
from core.domain.secrets import build_gcp_secret_manager_readiness
from tests.fixtures.synthetic_gcp_secret_refs import (
    GCP_REHEARSAL_CONFIG,
    synthetic_gcp_fake_client,
    synthetic_gcp_material_values,
)


def test_default_readiness_still_disabled() -> None:
    readiness = build_internal_endpoint_readiness({})
    body = readiness.to_safe_dict()

    assert body["secret_manager"]["backend"] == "disabled"
    assert body["secret_manager"]["gcp"]["can_resolve"] is False
    assert body["secret_manager"]["gcp"]["network_allowed"] is False


def test_rehearsal_readiness_safe() -> None:
    readiness = build_gcp_secret_manager_readiness(
        GCP_REHEARSAL_CONFIG,
        client=synthetic_gcp_fake_client(),
        allow_test_resolution=True,
        resolved_refs_count=len(synthetic_gcp_material_values()),
    )

    assert readiness.rehearsal_available is True
    assert readiness.resolver_mode == "fake_test"
    assert readiness.resolved_refs_count == len(synthetic_gcp_material_values())
    assert readiness.secret_values_exposed is False


def test_readiness_has_no_secret_values() -> None:
    readiness = build_gcp_secret_manager_readiness(
        GCP_REHEARSAL_CONFIG,
        client=synthetic_gcp_fake_client(),
        allow_test_resolution=True,
        resolved_refs_count=len(synthetic_gcp_material_values()),
    )
    rendered = str(readiness.to_safe_dict())

    for material in synthetic_gcp_material_values():
        assert material not in rendered


def test_gcp_network_allowed_false() -> None:
    readiness = build_gcp_secret_manager_readiness(
        GCP_REHEARSAL_CONFIG,
        client=synthetic_gcp_fake_client(),
        allow_test_resolution=True,
    )

    assert readiness.network_allowed is False


def test_provider_egress_false_in_runtime_readiness() -> None:
    readiness = build_internal_endpoint_readiness(GCP_REHEARSAL_CONFIG)
    body = readiness.to_safe_dict()

    assert body["provider_egress_enabled"] is False
    assert body["live_dispatch_enabled"] is False
