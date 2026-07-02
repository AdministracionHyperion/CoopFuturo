"""GCP Secret Manager resolver skeleton."""

from __future__ import annotations

from core.domain.secrets.gcp.gcp_secret_manager_client import (
    DisabledGcpSecretManagerClient,
    FakeGcpSecretManagerClient,
    GcpSecretManagerClientPort,
)
from core.domain.secrets.gcp.gcp_secret_manager_config import GcpSecretManagerConfig
from core.domain.secrets.secret_manager_backend import SecretManagerBackend
from core.domain.secrets.secret_manager_resolver import (
    SecretManagerHealth,
    SecretManagerResolverPort,
)
from core.domain.secrets.secret_ref import SecretRef
from core.domain.secrets.secret_resolution_result import (
    SecretResolutionResult,
    SecretResolutionSource,
)


class GcpSecretManagerResolver(SecretManagerResolverPort):
    backend = SecretManagerBackend.FUTURE_GCP_MANAGER

    def __init__(
        self,
        config: GcpSecretManagerConfig | None = None,
        *,
        client: GcpSecretManagerClientPort | None = None,
        allow_test_resolution: bool = False,
    ) -> None:
        self._config = config or GcpSecretManagerConfig()
        self._client = client or DisabledGcpSecretManagerClient()
        self._allow_test_resolution = allow_test_resolution

    @property
    def source(self) -> SecretResolutionSource:
        if self._allow_test_resolution and isinstance(
            self._client,
            FakeGcpSecretManagerClient,
        ):
            return SecretResolutionSource.IN_MEMORY_TEST
        return SecretResolutionSource.FUTURE_MANAGER

    def can_resolve(self, ref: SecretRef) -> bool:
        health = self._client.health()
        return (
            self._allow_test_resolution
            and isinstance(self._client, FakeGcpSecretManagerClient)
            and health.can_access
            and self._client.access_secret(ref).is_available
        )

    def resolve(self, ref: SecretRef) -> SecretResolutionResult:
        if not self.can_resolve(ref):
            return SecretResolutionResult.unavailable(ref.name, source=self.source)
        return self._client.access_secret(ref)

    def describe(self, ref: SecretRef) -> dict[str, str | bool | None]:
        if not self.can_resolve(ref):
            return SecretResolutionResult.unavailable(
                ref.name,
                source=self.source,
            ).to_safe_dict()
        return self._client.describe_secret(ref).to_safe_dict()

    def health(self) -> SecretManagerHealth:
        client_health = self._client.health()
        blockers = list(client_health.blockers)
        warnings = list(client_health.warnings)

        if not self._config.backend_enabled:
            blockers.append("gcp_secret_manager_backend_disabled")
        if not self._allow_test_resolution:
            blockers.append("secret_manager_not_implemented")
        if self._config.allow_network:
            blockers.append("gcp_secret_manager_network_blocked")

        can_resolve = (
            self._allow_test_resolution
            and isinstance(self._client, FakeGcpSecretManagerClient)
            and client_health.can_access
            and not self._config.allow_network
        )

        return SecretManagerHealth(
            backend=self.backend,
            configured=self._config.configured,
            available=can_resolve,
            can_resolve=can_resolve,
            blockers=_dedupe(blockers),
            warnings=_dedupe(warnings),
            secret_values_exposed=False,
        )


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
