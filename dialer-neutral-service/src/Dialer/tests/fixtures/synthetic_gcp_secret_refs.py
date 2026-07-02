"""Synthetic GCP Secret Manager refs for H15 rehearsal tests."""

from __future__ import annotations

from core.domain.secrets.provider_secret_refs import ProviderSecretRefs
from core.domain.secrets.gcp.gcp_secret_manager_client import (
    FakeGcpSecretManagerClient,
)
from core.domain.secrets.gcp.gcp_secret_manager_config import GcpSecretManagerConfig
from core.domain.secrets.gcp.gcp_secret_manager_rehearsal import (
    GCP_REHEARSAL_CONFIG,
    GCP_REHEARSAL_MATERIAL,
    GCP_REHEARSAL_PROVIDER_CONFIG,
)
from core.domain.secrets.secret_ref import SecretRef


SAFE_GCP_PROJECT_REF = GCP_REHEARSAL_CONFIG["GCP_SECRET_MANAGER_PROJECT_REF"]
SAFE_GCP_PROVIDER_REF_CONFIG = dict(GCP_REHEARSAL_PROVIDER_CONFIG)
SAFE_GCP_TEST_MATERIAL = dict(GCP_REHEARSAL_MATERIAL)


def synthetic_gcp_config() -> GcpSecretManagerConfig:
    return GcpSecretManagerConfig(
        project_ref=SecretRef(SAFE_GCP_PROJECT_REF),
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


def synthetic_gcp_provider_secret_refs() -> ProviderSecretRefs:
    return ProviderSecretRefs.from_config(SAFE_GCP_PROVIDER_REF_CONFIG)


def synthetic_gcp_fake_client() -> FakeGcpSecretManagerClient:
    return FakeGcpSecretManagerClient(
        SAFE_GCP_TEST_MATERIAL,
        allow_in_tests=True,
    )


def synthetic_gcp_material_values() -> tuple[str, ...]:
    return tuple(SAFE_GCP_TEST_MATERIAL.values())


def synthetic_gcp_ref_names() -> tuple[str, ...]:
    return tuple(SAFE_GCP_TEST_MATERIAL.keys())
