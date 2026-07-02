"""Secret resolution result with redacted output semantics."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import StrEnum


class SecretResolutionSource(StrEnum):
    DISABLED = "disabled"
    IN_MEMORY_TEST = "in_memory_test"
    FUTURE_MANAGER = "future_secret_manager"


@dataclass(frozen=True)
class SecretResolutionResult:
    ref_name: str
    is_resolved: bool
    is_available: bool
    source: SecretResolutionSource
    redacted_fingerprint: str | None = None
    _secret_material: str | None = field(default=None, repr=False, compare=False)

    @classmethod
    def unavailable(
        cls,
        ref_name: str,
        *,
        source: SecretResolutionSource = SecretResolutionSource.DISABLED,
    ) -> "SecretResolutionResult":
        return cls(
            ref_name=ref_name,
            is_resolved=False,
            is_available=False,
            source=source,
        )

    @classmethod
    def resolved_for_internal_use_only(
        cls,
        ref_name: str,
        secret_material: str,
        *,
        source: SecretResolutionSource,
    ) -> "SecretResolutionResult":
        return cls(
            ref_name=ref_name,
            is_resolved=True,
            is_available=True,
            source=source,
            redacted_fingerprint=_fingerprint(secret_material),
            _secret_material=secret_material,
        )

    def to_safe_dict(self) -> dict[str, str | bool | None]:
        return {
            "ref_name": self.ref_name,
            "is_resolved": self.is_resolved,
            "is_available": self.is_available,
            "source": self.source.value,
            "redacted_fingerprint": self.redacted_fingerprint,
        }

    def get_secret_material_for_internal_use_only(self) -> str | None:
        return self._secret_material


def _fingerprint(secret_material: str) -> str:
    digest = hashlib.sha256(secret_material.encode("utf-8")).hexdigest()
    return f"sha256:{digest[:12]}"
