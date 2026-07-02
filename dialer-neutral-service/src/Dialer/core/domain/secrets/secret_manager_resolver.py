"""Secret Manager resolver contract.

The sanitized implementation is a contract only. Future cloud backends never
call a network here and never return values.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field

from core.domain.secrets.secret_manager_backend import (
    FUTURE_SECRET_MANAGER_BACKENDS,
    SecretManagerBackend,
)
from core.domain.secrets.secret_ref import SecretRef
from core.domain.secrets.secret_ref_resolver import InMemoryTestSecretRefResolver
from core.domain.secrets.secret_resolution_result import (
    SecretResolutionResult,
    SecretResolutionSource,
)


@dataclass(frozen=True)
class SecretManagerHealth:
    backend: SecretManagerBackend = SecretManagerBackend.DISABLED
    configured: bool = False
    available: bool = False
    can_resolve: bool = False
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    secret_values_exposed: bool = False

    def to_safe_dict(self) -> dict[str, str | bool | list[str]]:
        return {
            "backend": self.backend.value,
            "configured": self.configured,
            "available": self.available,
            "can_resolve": self.can_resolve,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "secret_values_exposed": self.secret_values_exposed,
        }


class SecretManagerResolverPort(ABC):
    backend = SecretManagerBackend.DISABLED

    @property
    def source(self) -> SecretResolutionSource:
        return SecretResolutionSource.DISABLED

    @abstractmethod
    def can_resolve(self, ref: SecretRef) -> bool:
        ...

    @abstractmethod
    def resolve(self, ref: SecretRef) -> SecretResolutionResult:
        ...

    @abstractmethod
    def describe(self, ref: SecretRef) -> dict[str, str | bool | None]:
        ...

    @abstractmethod
    def health(self) -> SecretManagerHealth:
        ...


class DisabledSecretManagerResolver(SecretManagerResolverPort):
    backend = SecretManagerBackend.DISABLED

    def can_resolve(self, ref: SecretRef) -> bool:
        return False

    def resolve(self, ref: SecretRef) -> SecretResolutionResult:
        return SecretResolutionResult.unavailable(ref.name, source=self.source)

    def describe(self, ref: SecretRef) -> dict[str, str | bool | None]:
        return self.resolve(ref).to_safe_dict()

    def health(self) -> SecretManagerHealth:
        return SecretManagerHealth(
            backend=self.backend,
            configured=False,
            available=False,
            can_resolve=False,
            blockers=["secret_manager_disabled"],
            secret_values_exposed=False,
        )


class FutureSecretManagerResolver(SecretManagerResolverPort):
    def __init__(
        self,
        backend: SecretManagerBackend,
        *,
        config_refs: Mapping[str, str] | None = None,
    ) -> None:
        if backend not in FUTURE_SECRET_MANAGER_BACKENDS:
            raise ValueError("FutureSecretManagerResolver requires a future backend")
        self.backend = backend
        self._config_refs = dict(config_refs or {})

    @property
    def source(self) -> SecretResolutionSource:
        return SecretResolutionSource.FUTURE_MANAGER

    def can_resolve(self, ref: SecretRef) -> bool:
        return False

    def resolve(self, ref: SecretRef) -> SecretResolutionResult:
        return SecretResolutionResult.unavailable(ref.name, source=self.source)

    def describe(self, ref: SecretRef) -> dict[str, str | bool | None]:
        return self.resolve(ref).to_safe_dict()

    def health(self) -> SecretManagerHealth:
        return SecretManagerHealth(
            backend=self.backend,
            configured=bool(self._config_refs),
            available=False,
            can_resolve=False,
            blockers=["secret_manager_not_implemented"],
            secret_values_exposed=False,
        )


class InMemoryTestSecretManagerResolver(SecretManagerResolverPort):
    backend = SecretManagerBackend.IN_MEMORY_TEST

    def __init__(
        self,
        values: Mapping[str, str],
        *,
        allow_in_tests: bool = False,
    ) -> None:
        if not allow_in_tests:
            raise RuntimeError("InMemoryTestSecretManagerResolver is test-only")
        self._delegate = InMemoryTestSecretRefResolver(
            values,
            allow_in_tests=allow_in_tests,
        )

    @property
    def source(self) -> SecretResolutionSource:
        return SecretResolutionSource.IN_MEMORY_TEST

    def can_resolve(self, ref: SecretRef) -> bool:
        return self._delegate.can_resolve(ref)

    def resolve(self, ref: SecretRef) -> SecretResolutionResult:
        return self._delegate.resolve(ref)

    def describe(self, ref: SecretRef) -> dict[str, str | bool | None]:
        return self._delegate.describe(ref)

    def health(self) -> SecretManagerHealth:
        return SecretManagerHealth(
            backend=self.backend,
            configured=True,
            available=True,
            can_resolve=True,
            warnings=["in_memory_test_secret_manager_test_only"],
            secret_values_exposed=False,
        )
