"""Provider secret reference groups."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from core.domain.secrets.secret_ref import SecretRef


@dataclass(frozen=True)
class ProviderSecretRefs:
    elevenlabs_api_key_ref: SecretRef | None = None
    elevenlabs_agent_ref: SecretRef | None = None
    elevenlabs_phone_number_ref: SecretRef | None = None
    elevenlabs_webhook_secret_ref: SecretRef | None = None
    elevenlabs_workspace_ref: SecretRef | None = None
    sip_trunk_ref: SecretRef | None = None
    sip_provider_config_ref: SecretRef | None = None

    @classmethod
    def from_config(
        cls,
        config: Mapping[str, Any] | None,
    ) -> "ProviderSecretRefs":
        config = config or {}
        return cls(
            elevenlabs_api_key_ref=SecretRef.from_optional(
                _config_get(config, "ELEVENLABS_API_KEY_REF"),
                provider="elevenlabs",
                context="api-key",
            ),
            elevenlabs_agent_ref=SecretRef.from_optional(
                _config_get(config, "ELEVENLABS_AGENT_REF"),
                provider="elevenlabs",
                context="agent",
            ),
            elevenlabs_phone_number_ref=SecretRef.from_optional(
                _config_get(config, "ELEVENLABS_PHONE_NUMBER_REF"),
                provider="elevenlabs",
                context="number",
            ),
            elevenlabs_webhook_secret_ref=SecretRef.from_optional(
                _config_get(config, "ELEVENLABS_WEBHOOK_SECRET_REF"),
                provider="elevenlabs",
                context="webhook",
            ),
            elevenlabs_workspace_ref=SecretRef.from_optional(
                _config_get(config, "ELEVENLABS_WORKSPACE_REF"),
                provider="elevenlabs",
                context="workspace",
            ),
            sip_trunk_ref=SecretRef.from_optional(
                _config_get(config, "SIP_TRUNK_REF"),
                provider="sip",
                context="trunk",
            ),
            sip_provider_config_ref=SecretRef.from_optional(
                _config_get(config, "SIP_PROVIDER_CONFIG_REF"),
                provider="sip",
                context="provider-config",
            ),
        )

    @property
    def api_key_ref_declared(self) -> bool:
        return self.elevenlabs_api_key_ref is not None

    @property
    def agent_ref_declared(self) -> bool:
        return self.elevenlabs_agent_ref is not None

    @property
    def phone_number_ref_declared(self) -> bool:
        return self.elevenlabs_phone_number_ref is not None

    @property
    def webhook_secret_ref_declared(self) -> bool:
        return self.elevenlabs_webhook_secret_ref is not None

    @property
    def sip_trunk_ref_declared(self) -> bool:
        return self.sip_trunk_ref is not None

    @property
    def workspace_ref_declared(self) -> bool:
        return self.elevenlabs_workspace_ref is not None

    @property
    def sip_provider_config_ref_declared(self) -> bool:
        return self.sip_provider_config_ref is not None

    def required_refs(self) -> tuple[SecretRef | None, ...]:
        return (
            self.elevenlabs_api_key_ref,
            self.elevenlabs_agent_ref,
            self.elevenlabs_phone_number_ref,
            self.elevenlabs_webhook_secret_ref,
            self.sip_trunk_ref,
        )

    def declared_required_refs(self) -> tuple[SecretRef, ...]:
        return tuple(ref for ref in self.required_refs() if ref is not None)

    def all_declared_refs(self) -> tuple[SecretRef, ...]:
        return tuple(
            ref
            for ref in (
                self.elevenlabs_api_key_ref,
                self.elevenlabs_agent_ref,
                self.elevenlabs_phone_number_ref,
                self.elevenlabs_webhook_secret_ref,
                self.elevenlabs_workspace_ref,
                self.sip_trunk_ref,
                self.sip_provider_config_ref,
            )
            if ref is not None
        )

    def missing_required_blockers(self) -> list[str]:
        blockers: list[str] = []
        if not self.api_key_ref_declared:
            blockers.append("missing_elevenlabs_api_key_ref")
        if not self.agent_ref_declared:
            blockers.append("missing_elevenlabs_agent_ref")
        if not self.phone_number_ref_declared:
            blockers.append("missing_elevenlabs_phone_number_ref")
        if not self.webhook_secret_ref_declared:
            blockers.append("missing_elevenlabs_webhook_secret_ref")
        if not self.sip_trunk_ref_declared:
            blockers.append("missing_sip_trunk_ref")
        return blockers

    def to_presence_dict(self) -> dict[str, bool]:
        return {
            "api_key_ref_declared": self.api_key_ref_declared,
            "agent_ref_declared": self.agent_ref_declared,
            "number_ref_declared": self.phone_number_ref_declared,
            "webhook_secret_ref_declared": self.webhook_secret_ref_declared,
            "workspace_ref_declared": self.workspace_ref_declared,
            "sip_trunk_ref_declared": self.sip_trunk_ref_declared,
            "sip_provider_config_ref_declared": self.sip_provider_config_ref_declared,
        }


@dataclass(frozen=True)
class ProviderConfigRef:
    provider_name: str
    refs: ProviderSecretRefs

    @classmethod
    def elevenlabs_from_config(
        cls,
        config: Mapping[str, Any] | None,
    ) -> "ProviderConfigRef":
        return cls(
            provider_name="elevenlabs",
            refs=ProviderSecretRefs.from_config(config),
        )

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            **self.refs.to_presence_dict(),
        }


def _config_get(config: Mapping[str, Any], key: str) -> str:
    value = config.get(key, "")
    return "" if value is None else str(value)
