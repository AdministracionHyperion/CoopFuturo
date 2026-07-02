from __future__ import annotations

from core.domain.secrets.gcp.gcp_secret_manager_rehearsal import (
    run_gcp_secret_manager_resolution_rehearsal,
)
from tests.fixtures.synthetic_gcp_secret_refs import synthetic_gcp_material_values


def test_rehearsal_succeeds() -> None:
    result = run_gcp_secret_manager_resolution_rehearsal()

    assert result.backend == "future_gcp_secret_manager"
    assert result.resolver_mode == "fake_test"


def test_uses_fake_gcp_secret_manager_client() -> None:
    result = run_gcp_secret_manager_resolution_rehearsal()

    assert result.fake_client_used is True


def test_does_not_use_disabled_client_for_rehearsal() -> None:
    result = run_gcp_secret_manager_resolution_rehearsal()

    assert result.disabled_client_used is False


def test_does_not_call_network_or_cloud_cli() -> None:
    result = run_gcp_secret_manager_resolution_rehearsal()

    assert result.network_used is False
    assert result.gcp_secret_manager_used is False
    assert result.gcloud_used is False
    assert result.real_secret_manager_used is False


def test_resolves_expected_test_only_refs() -> None:
    result = run_gcp_secret_manager_resolution_rehearsal()

    assert result.refs_declared_count == len(synthetic_gcp_material_values())
    assert result.resolved_count == len(synthetic_gcp_material_values())


def test_provider_egress_and_live_calls_false() -> None:
    result = run_gcp_secret_manager_resolution_rehearsal()

    assert result.provider_egress_allowed is False
    assert result.live_calls_allowed is False


def test_secret_values_exposed_false() -> None:
    result = run_gcp_secret_manager_resolution_rehearsal()

    assert result.secret_values_exposed is False
    assert result.readiness_secret_values_exposed is False
