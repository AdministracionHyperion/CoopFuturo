"""Policy for the GCP Secret Manager skeleton config."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from core.domain.secrets.gcp.gcp_secret_manager_config import (
    GcpSecretManagerConfig,
    gcp_config_from_mapping,
)
from core.domain.secrets.secret_manager_backend import SecretManagerBackend
from core.domain.secrets.secret_manager_config_policy import (
    SecretManagerConfigPolicyViolation,
    validate_secret_manager_config_policy,
)
from core.domain.secrets.secret_ref_policy import SecretRefPolicyViolation


_RAW_GCP_FIELDS = {
    "GOOGLE_APPLICATION_CREDENTIALS",
    "GOOGLE_CLOUD_PRIVATE_KEY",
    "GCP_SERVICE_ACCOUNT_JSON",
    "GCP_ACCESS_TOKEN",
}
_JSON_MARKERS = (
    '"type": "service_account"',
    '"private_key_id"',
    '"client_email"',
)
_KEY_BLOCK_RE = re.compile(
    r"-{5}BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-{5}",
    re.I,
)
_CRED_PATH_RE = re.compile(r"(?:^|[\\/])(?:[^\\/]+)\.(?:json|p12|pem|key)$", re.I)
_MATERIAL_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:ya29|gh[pousr]|sk|xi)[_-][A-Za-z0-9_:-]{12,}",
    re.I,
)
_PROJECT_ID_RE = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")
_PRODUCTION_ENVS = {"prod", "production"}


class GcpSecretManagerConfigPolicyViolation(ValueError):
    """Raised when GCP skeleton config would require real credentials or network."""


def validate_gcp_secret_manager_config(
    config: Mapping[str, Any] | None = None,
    *,
    allow_test_backend: bool = False,
) -> GcpSecretManagerConfig:
    config = config or {}
    _reject_gcp_material(config)
    try:
        gcp_config = gcp_config_from_mapping(config)
    except SecretRefPolicyViolation as exc:
        raise GcpSecretManagerConfigPolicyViolation(str(exc)) from exc

    backend = str(config.get("SECRET_MANAGER_BACKEND", "")).strip().lower()
    if backend:
        try:
            policy = validate_secret_manager_config_policy(config)
        except SecretManagerConfigPolicyViolation as exc:
            raise GcpSecretManagerConfigPolicyViolation(str(exc)) from exc
        if policy.backend not in {
            SecretManagerBackend.DISABLED,
            SecretManagerBackend.FUTURE_GCP_MANAGER,
        }:
            raise GcpSecretManagerConfigPolicyViolation(
                "GCP skeleton only supports disabled or future GCP backend"
            )

    if gcp_config.allow_network:
        raise GcpSecretManagerConfigPolicyViolation(
            "GCP Secret Manager network access is disabled in sanitized runtime"
        )
    if gcp_config.backend_enabled and not allow_test_backend:
        raise GcpSecretManagerConfigPolicyViolation(
            "GCP Secret Manager backend cannot be enabled in sanitized runtime"
        )
    if gcp_config.environment in _PRODUCTION_ENVS and gcp_config.backend_enabled:
        raise GcpSecretManagerConfigPolicyViolation(
            "production GCP Secret Manager backend is not ready in sanitized runtime"
        )
    if gcp_config.project_ref is not None:
        project_name = gcp_config.project_ref.name
        if _PROJECT_ID_RE.fullmatch(project_name) and "/" not in project_name:
            raise GcpSecretManagerConfigPolicyViolation(
                "GCP project must be declared as a ref placeholder"
            )

    return gcp_config


def _reject_gcp_material(config: Mapping[str, Any]) -> None:
    for key, raw_value in config.items():
        value = "" if raw_value is None else str(raw_value)
        if key in _RAW_GCP_FIELDS and value.strip():
            raise GcpSecretManagerConfigPolicyViolation(
                "raw GCP credential material is not allowed"
            )
        if _contains_gcp_material(value):
            raise GcpSecretManagerConfigPolicyViolation(
                "GCP config contains credential-like material"
            )


def _contains_gcp_material(value: str) -> bool:
    stripped = str(value or "").strip()
    if not stripped:
        return False
    return (
        bool(_KEY_BLOCK_RE.search(stripped))
        or bool(_MATERIAL_RE.search(stripped))
        or bool(_CRED_PATH_RE.search(stripped))
        or any(marker in stripped for marker in _JSON_MARKERS)
    )
