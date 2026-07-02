"""GCP Secret Manager skeleton config.

This model stores refs and switches only. It never accepts credential material
and never enables network access by default.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from core.domain.secrets.secret_ref import SecretRef


@dataclass(frozen=True)
class GcpSecretManagerConfig:
    project_ref: SecretRef | None = field(default=None, repr=False)
    environment: str = "test"
    service: str = "dialer"
    backend_enabled: bool = False
    allow_network: bool = False
    config_ref: SecretRef | None = field(default=None, repr=False)
    credentials_ref: SecretRef | None = field(default=None, repr=False)
    audit_enabled: bool = False

    @property
    def configured(self) -> bool:
        return any((self.project_ref, self.config_ref, self.credentials_ref))

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "project_ref_present": self.project_ref is not None,
            "environment": self.environment,
            "service": self.service,
            "backend_enabled": self.backend_enabled,
            "network_allowed": self.allow_network,
            "config_ref_present": self.config_ref is not None,
            "credentials_ref_present": self.credentials_ref is not None,
            "audit_enabled": self.audit_enabled,
        }


def gcp_config_from_mapping(
    config: Mapping[str, Any] | None = None,
) -> GcpSecretManagerConfig:
    config = config or {}
    return GcpSecretManagerConfig(
        project_ref=_optional_ref(config, "GCP_SECRET_MANAGER_PROJECT_REF"),
        environment=(
            _config_get(config, "GCP_SECRET_MANAGER_ENVIRONMENT")
            or _config_get(config, "SECRET_MANAGER_ENVIRONMENT")
            or _config_get(config, "DIALER_RUNTIME_ENV")
            or "test"
        )
        .strip()
        .lower(),
        service=_safe_service_name(_config_get(config, "GCP_SECRET_MANAGER_SERVICE")),
        backend_enabled=_truthy(config, "GCP_SECRET_MANAGER_BACKEND_ENABLED"),
        allow_network=_truthy(config, "GCP_SECRET_MANAGER_ALLOW_NETWORK"),
        config_ref=_optional_ref(config, "GCP_SECRET_MANAGER_CONFIG_REF"),
        credentials_ref=_optional_ref(config, "GCP_SECRET_MANAGER_CREDENTIALS_REF"),
        audit_enabled=_truthy(config, "GCP_SECRET_MANAGER_AUDIT_ENABLED"),
    )


def _optional_ref(config: Mapping[str, Any], key: str) -> SecretRef | None:
    value = _config_get(config, key).strip()
    return SecretRef(value) if value else None


def _safe_service_name(value: str) -> str:
    service = str(value or "dialer").strip().lower().replace(" ", "-")
    return service or "dialer"


def _truthy(config: Mapping[str, Any], key: str) -> bool:
    return _config_get(config, key).strip().lower() in {"1", "true", "yes", "on"}


def _config_get(
    config: Mapping[str, Any] | None,
    key: str,
    default: str = "",
) -> str:
    if config is None:
        return default
    value = config.get(key, default)
    return "" if value is None else str(value)
