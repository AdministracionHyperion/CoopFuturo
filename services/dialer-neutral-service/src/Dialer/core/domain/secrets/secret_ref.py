"""Secret reference value object."""

from __future__ import annotations

from dataclasses import dataclass

from core.domain.secrets.secret_ref_policy import validate_secret_ref_name


@dataclass(frozen=True)
class SecretRef:
    name: str
    provider: str | None = None
    context: str | None = None
    environment: str | None = None
    service: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", validate_secret_ref_name(self.name))

    @classmethod
    def from_optional(
        cls,
        name: str | None,
        *,
        provider: str | None = None,
        context: str | None = None,
        environment: str | None = None,
        service: str | None = None,
    ) -> "SecretRef | None":
        if name is None or not str(name).strip():
            return None
        return cls(
            name=str(name),
            provider=provider,
            context=context,
            environment=environment,
            service=service,
        )

    def to_safe_dict(self) -> dict[str, str | None]:
        return {
            "name": self.name,
            "provider": self.provider,
            "context": self.context,
            "environment": self.environment,
            "service": self.service,
        }
