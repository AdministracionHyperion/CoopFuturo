"""GCP Secret Manager client ports.

No Google SDK is imported here. The fake client is for tests only.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field

from core.domain.secrets.secret_ref import SecretRef
from core.domain.secrets.secret_ref_policy import validate_synthetic_test_material
from core.domain.secrets.secret_resolution_result import (
    SecretResolutionResult,
    SecretResolutionSource,
)


@dataclass(frozen=True)
class GcpClientHealth:
    enabled: bool = False
    configured: bool = False
    network_allowed: bool = False
    available: bool = False
    can_access: bool = False
    network_calls: int = 0
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    secret_values_exposed: bool = False

    def to_safe_dict(self) -> dict[str, str | bool | int | list[str]]:
        return {
            "enabled": self.enabled,
            "configured": self.configured,
            "network_allowed": self.network_allowed,
            "available": self.available,
            "can_access": self.can_access,
            "network_calls": self.network_calls,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "secret_values_exposed": self.secret_values_exposed,
        }


class GcpSecretManagerClientPort(ABC):
    @abstractmethod
    def health(self) -> GcpClientHealth:
        ...

    @abstractmethod
    def describe_secret(self, secret_ref: SecretRef) -> SecretResolutionResult:
        ...

    @abstractmethod
    def access_secret(self, secret_ref: SecretRef) -> SecretResolutionResult:
        ...


class DisabledGcpSecretManagerClient(GcpSecretManagerClientPort):
    def health(self) -> GcpClientHealth:
        return GcpClientHealth(
            enabled=False,
            configured=False,
            network_allowed=False,
            available=False,
            can_access=False,
            network_calls=0,
            blockers=["gcp_secret_manager_disabled"],
            secret_values_exposed=False,
        )

    def describe_secret(self, secret_ref: SecretRef) -> SecretResolutionResult:
        return SecretResolutionResult.unavailable(
            secret_ref.name,
            source=SecretResolutionSource.FUTURE_MANAGER,
        )

    def access_secret(self, secret_ref: SecretRef) -> SecretResolutionResult:
        return SecretResolutionResult.unavailable(
            secret_ref.name,
            source=SecretResolutionSource.FUTURE_MANAGER,
        )


class FakeGcpSecretManagerClient(GcpSecretManagerClientPort):
    def __init__(
        self,
        values: Mapping[str, str],
        *,
        allow_in_tests: bool = False,
    ) -> None:
        if not allow_in_tests:
            raise RuntimeError("FakeGcpSecretManagerClient is test-only")
        self._values = {
            SecretRef(ref_name).name: validate_synthetic_test_material(material)
            for ref_name, material in values.items()
        }
        self._network_calls = 0

    def health(self) -> GcpClientHealth:
        return GcpClientHealth(
            enabled=True,
            configured=True,
            network_allowed=False,
            available=True,
            can_access=True,
            network_calls=self._network_calls,
            warnings=["fake_gcp_secret_manager_test_only"],
            secret_values_exposed=False,
        )

    def describe_secret(self, secret_ref: SecretRef) -> SecretResolutionResult:
        if secret_ref.name not in self._values:
            return SecretResolutionResult.unavailable(
                secret_ref.name,
                source=SecretResolutionSource.IN_MEMORY_TEST,
            )
        return SecretResolutionResult(
            ref_name=secret_ref.name,
            is_resolved=True,
            is_available=True,
            source=SecretResolutionSource.IN_MEMORY_TEST,
            redacted_fingerprint=None,
        )

    def access_secret(self, secret_ref: SecretRef) -> SecretResolutionResult:
        if secret_ref.name not in self._values:
            return SecretResolutionResult.unavailable(
                secret_ref.name,
                source=SecretResolutionSource.IN_MEMORY_TEST,
            )
        return SecretResolutionResult.resolved_for_internal_use_only(
            secret_ref.name,
            self._values[secret_ref.name],
            source=SecretResolutionSource.IN_MEMORY_TEST,
        )
