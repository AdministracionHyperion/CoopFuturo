"""Secret reference resolver boundary."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping

from core.domain.secrets.secret_ref import SecretRef
from core.domain.secrets.secret_ref_policy import validate_synthetic_test_material
from core.domain.secrets.secret_resolution_result import (
    SecretResolutionResult,
    SecretResolutionSource,
)


class SecretRefResolverPort(ABC):
    source = SecretResolutionSource.FUTURE_MANAGER

    @abstractmethod
    def can_resolve(self, ref: SecretRef) -> bool:
        ...

    @abstractmethod
    def resolve(self, ref: SecretRef) -> SecretResolutionResult:
        ...

    @abstractmethod
    def describe(self, ref: SecretRef) -> dict[str, str | bool | None]:
        ...


class DisabledSecretRefResolver(SecretRefResolverPort):
    source = SecretResolutionSource.DISABLED

    def can_resolve(self, ref: SecretRef) -> bool:
        return False

    def resolve(self, ref: SecretRef) -> SecretResolutionResult:
        return SecretResolutionResult.unavailable(ref.name, source=self.source)

    def describe(self, ref: SecretRef) -> dict[str, str | bool | None]:
        return self.resolve(ref).to_safe_dict()


class InMemoryTestSecretRefResolver(SecretRefResolverPort):
    source = SecretResolutionSource.IN_MEMORY_TEST
    mode = SecretResolutionSource.IN_MEMORY_TEST.value

    def __init__(
        self,
        values: Mapping[str, str],
        *,
        allow_in_tests: bool = False,
    ) -> None:
        if not allow_in_tests:
            raise RuntimeError("InMemoryTestSecretRefResolver is test-only")
        self._values = {
            SecretRef(ref_name).name: validate_synthetic_test_material(material)
            for ref_name, material in values.items()
        }

    def can_resolve(self, ref: SecretRef) -> bool:
        return ref.name in self._values

    def resolve(self, ref: SecretRef) -> SecretResolutionResult:
        if not self.can_resolve(ref):
            return SecretResolutionResult.unavailable(ref.name, source=self.source)
        return SecretResolutionResult.resolved_for_internal_use_only(
            ref.name,
            self._values[ref.name],
            source=self.source,
        )

    def describe(self, ref: SecretRef) -> dict[str, str | bool | None]:
        return self.resolve(ref).to_safe_dict()
