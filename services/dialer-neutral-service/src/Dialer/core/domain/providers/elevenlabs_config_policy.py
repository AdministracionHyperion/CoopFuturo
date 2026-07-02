"""Sanitized ElevenLabs config policy.

The policy validates ref-shaped config only. It does not read environment
files, call Secret Manager, instantiate the provider SDK, or contact
ElevenLabs.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from core.domain.secrets import ProviderSecretRefs, SecretRefPolicyViolation


ALLOWED_ELEVENLABS_CONFIG_FIELDS = frozenset(
    {
        "ELEVENLABS_API_KEY_REF",
        "ELEVENLABS_AGENT_REF",
        "ELEVENLABS_PHONE_NUMBER_REF",
        "ELEVENLABS_WEBHOOK_SECRET_REF",
        "ELEVENLABS_WORKSPACE_REF",
        "SIP_TRUNK_REF",
        "SIP_PROVIDER_CONFIG_REF",
        "ELEVENLABS_PROVIDER_MODE",
        "ELEVENLABS_PROVIDER_EGRESS_ENABLED",
        "ELEVENLABS_LIVE_CALLS_ENABLED",
    }
)
REQUIRED_SANDBOX_REF_FIELDS = (
    "ELEVENLABS_API_KEY_REF",
    "ELEVENLABS_AGENT_REF",
    "ELEVENLABS_PHONE_NUMBER_REF",
    "ELEVENLABS_WEBHOOK_SECRET_REF",
    "SIP_TRUNK_REF",
)
OPTIONAL_REF_FIELDS = (
    "ELEVENLABS_WORKSPACE_REF",
    "SIP_PROVIDER_CONFIG_REF",
)
_REF_FIELDS = REQUIRED_SANDBOX_REF_FIELDS + OPTIONAL_REF_FIELDS
_RAW_VALUE_FIELDS = (
    "ELEVENLABS_API_KEY",
    "ELEVENLABS_WEBHOOK_SECRET",
    "SIP_PASSWORD",
    "DEMO_AGENT_ID",
    "FALLBACK_DDI_PHONE_NUMBER",
    "FALLBACK_DDI_PHONE_NUMBER_ID",
)
_VALID_PROVIDER_MODES = {"disabled", "sandbox_candidate", "future_live"}
_TRUE_VALUES = {"1", "true", "yes", "on", "enabled"}
_SAFE_FALSE_VALUES = {"", "0", "false", "no", "off", "disabled"}
_REAL_AGENT_ID_RE = re.compile(r"\bagent_[A-Za-z0-9_]{12,}\b")
_REAL_PHONE_NUMBER_ID_RE = re.compile(r"\bphnum_[A-Za-z0-9_]{12,}\b")
_E164_PHONE_RE = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")
_API_KEY_TOKEN_RE = re.compile(r"\b(?:sk|xi)_[A-Za-z0-9_]{12,}\b", re.I)
_WEBHOOK_SECRET_TOKEN_RE = re.compile(
    r"\b(?:whsec|webhooksecret|hooksecret)_[A-Za-z0-9_]{12,}\b",
    re.I,
)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\.")
_PRIVATE_KEY_RE = re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----")


class ElevenLabsConfigPolicyViolation(ValueError):
    """Raised when config contains real-looking provider material."""


@dataclass(frozen=True)
class ElevenLabsConfigPolicy:
    provider_mode: str = "disabled"
    provider_egress_enabled: bool = False
    live_calls_enabled: bool = False
    api_key_ref_present: bool = False
    agent_ref_present: bool = False
    phone_number_ref_present: bool = False
    webhook_secret_ref_present: bool = False
    workspace_ref_present: bool = False
    sip_trunk_ref_present: bool = False
    sip_provider_config_ref_present: bool = False
    provider_secret_refs: ProviderSecretRefs = field(default_factory=ProviderSecretRefs)
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "provider_mode": self.provider_mode,
            "provider_egress_enabled": self.provider_egress_enabled,
            "live_calls_enabled": self.live_calls_enabled,
            "api_key_ref_present": self.api_key_ref_present,
            "agent_ref_present": self.agent_ref_present,
            "phone_number_ref_present": self.phone_number_ref_present,
            "webhook_secret_ref_present": self.webhook_secret_ref_present,
            "workspace_ref_present": self.workspace_ref_present,
            "sip_trunk_ref_present": self.sip_trunk_ref_present,
            "sip_provider_config_ref_present": self.sip_provider_config_ref_present,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
        }


def validate_elevenlabs_config_policy(
    config: Mapping[str, Any] | None = None,
    *,
    strict_keys: bool = False,
) -> ElevenLabsConfigPolicy:
    """Validate conceptual ElevenLabs config without exposing values."""

    config = config or {}
    if strict_keys:
        unknown = sorted(set(config) - ALLOWED_ELEVENLABS_CONFIG_FIELDS)
        if unknown:
            raise ElevenLabsConfigPolicyViolation("unknown ElevenLabs config field")

    _reject_raw_provider_values(config)
    try:
        provider_secret_refs = ProviderSecretRefs.from_config(config)
    except SecretRefPolicyViolation as exc:
        raise ElevenLabsConfigPolicyViolation(str(exc)) from exc
    ref_presence = {
        "ELEVENLABS_API_KEY_REF": provider_secret_refs.api_key_ref_declared,
        "ELEVENLABS_AGENT_REF": provider_secret_refs.agent_ref_declared,
        "ELEVENLABS_PHONE_NUMBER_REF": provider_secret_refs.phone_number_ref_declared,
        "ELEVENLABS_WEBHOOK_SECRET_REF": (
            provider_secret_refs.webhook_secret_ref_declared
        ),
        "ELEVENLABS_WORKSPACE_REF": provider_secret_refs.workspace_ref_declared,
        "SIP_TRUNK_REF": provider_secret_refs.sip_trunk_ref_declared,
        "SIP_PROVIDER_CONFIG_REF": provider_secret_refs.sip_provider_config_ref_declared,
    }

    provider_mode = _provider_mode(config)
    provider_egress_enabled = _truthy(config, "ELEVENLABS_PROVIDER_EGRESS_ENABLED")
    live_calls_enabled = _truthy(config, "ELEVENLABS_LIVE_CALLS_ENABLED")
    blockers: list[str] = []
    warnings: list[str] = []

    if provider_mode == "future_live":
        blockers.append("future_live_blocked_in_sanitized")
    if provider_egress_enabled:
        blockers.append("provider_egress_requested_but_disabled_in_sanitized")
    if live_calls_enabled:
        blockers.append("live_calls_requested_but_disabled_in_sanitized")
    if provider_mode == "sandbox_candidate":
        for field in REQUIRED_SANDBOX_REF_FIELDS:
            if not ref_presence[field]:
                blockers.append(f"missing_{field.lower()}")
    if provider_mode == "disabled" and any(ref_presence.values()):
        warnings.append("refs_present_while_provider_mode_disabled")

    return ElevenLabsConfigPolicy(
        provider_mode=provider_mode,
        provider_egress_enabled=False,
        live_calls_enabled=False,
        api_key_ref_present=ref_presence["ELEVENLABS_API_KEY_REF"],
        agent_ref_present=ref_presence["ELEVENLABS_AGENT_REF"],
        phone_number_ref_present=ref_presence["ELEVENLABS_PHONE_NUMBER_REF"],
        webhook_secret_ref_present=ref_presence["ELEVENLABS_WEBHOOK_SECRET_REF"],
        workspace_ref_present=ref_presence["ELEVENLABS_WORKSPACE_REF"],
        sip_trunk_ref_present=ref_presence["SIP_TRUNK_REF"],
        sip_provider_config_ref_present=ref_presence["SIP_PROVIDER_CONFIG_REF"],
        provider_secret_refs=provider_secret_refs,
        blockers=blockers,
        warnings=warnings,
    )


def _reject_raw_provider_values(config: Mapping[str, Any]) -> None:
    for field in _RAW_VALUE_FIELDS:
        value = _config_get(config, field).strip()
        if value:
            raise ElevenLabsConfigPolicyViolation(
                "raw ElevenLabs provider value is not allowed"
            )


def _validate_ref_value(config: Mapping[str, Any], field: str) -> None:
    value = _config_get(config, field).strip()
    if not value:
        return
    if _contains_disallowed_material(value):
        raise ElevenLabsConfigPolicyViolation(
            "ElevenLabs ref contains provider material"
        )
    if any(char in value for char in ("\n", "\r", "\t", "@", "\\")):
        raise ElevenLabsConfigPolicyViolation("ElevenLabs ref is not a safe ref name")
    if "://" in value or "=" in value:
        raise ElevenLabsConfigPolicyViolation("ElevenLabs ref is not a safe ref name")


def _contains_disallowed_material(value: str) -> bool:
    return any(
        pattern.search(value)
        for pattern in (
            _REAL_AGENT_ID_RE,
            _REAL_PHONE_NUMBER_ID_RE,
            _E164_PHONE_RE,
            _API_KEY_TOKEN_RE,
            _WEBHOOK_SECRET_TOKEN_RE,
            _JWT_RE,
            _PRIVATE_KEY_RE,
        )
    )


def _provider_mode(config: Mapping[str, Any]) -> str:
    raw = _normalize(_config_get(config, "ELEVENLABS_PROVIDER_MODE", "disabled"))
    if not raw:
        return "disabled"
    if raw not in _VALID_PROVIDER_MODES:
        raise ElevenLabsConfigPolicyViolation("invalid ElevenLabs provider mode")
    return raw


def _ref_present(config: Mapping[str, Any], field: str) -> bool:
    return bool(_config_get(config, field).strip())


def _truthy(config: Mapping[str, Any], key: str) -> bool:
    value = _normalize(_config_get(config, key, "false"))
    if value in _TRUE_VALUES:
        return True
    if value in _SAFE_FALSE_VALUES:
        return False
    raise ElevenLabsConfigPolicyViolation("invalid ElevenLabs boolean flag")


def _config_get(
    config: Mapping[str, Any] | None,
    key: str,
    default: str = "",
) -> str:
    if config is None:
        return default
    value = config.get(key, default)
    return "" if value is None else str(value)


def _normalize(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")
