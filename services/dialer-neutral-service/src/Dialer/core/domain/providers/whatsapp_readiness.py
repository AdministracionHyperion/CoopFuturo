"""WhatsApp provider readiness model."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any


class WhatsAppProviderMode(StrEnum):
    DISABLED = "disabled"
    SANDBOX_CANDIDATE = "sandbox_candidate"
    FUTURE_LIVE = "future_live"


@dataclass(frozen=True)
class WhatsAppProviderReadiness:
    provider_name: str = "whatsapp"
    provider_mode: WhatsAppProviderMode = WhatsAppProviderMode.DISABLED
    provider_egress_enabled: bool = False
    send_enabled: bool = False
    graph_api_url_present: bool = False
    phone_number_id_present: bool = False
    access_token_present: bool = False
    access_token_source: str = "missing"
    dry_run_ready: bool = True
    live_ready: bool = False
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "provider_mode": self.provider_mode.value,
            "provider_egress_enabled": self.provider_egress_enabled,
            "send_enabled": self.send_enabled,
            "graph_api_url_present": self.graph_api_url_present,
            "phone_number_id_present": self.phone_number_id_present,
            "access_token_present": self.access_token_present,
            "access_token_source": self.access_token_source,
            "dry_run_ready": self.dry_run_ready,
            "live_ready": self.live_ready,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
        }


def build_whatsapp_provider_readiness(
    config: Mapping[str, Any] | None = None,
) -> WhatsAppProviderReadiness:
    config = config or {}
    mode = _provider_mode(_config_text(config, "WHATSAPP_PROVIDER_MODE", "disabled"))
    provider_egress_enabled = _config_bool(config, "WHATSAPP_PROVIDER_EGRESS_ENABLED")
    send_enabled = _config_bool(config, "WHATSAPP_SEND_ENABLED")
    graph_api_url_present = bool(_config_text(config, "WHATSAPP_GRAPH_API_URL"))
    phone_number_id_present = bool(_config_text(config, "WHATSAPP_PHONE_NUMBER_ID"))
    token_value_present = bool(_config_text(config, "WHATSAPP_ACCESS_TOKEN"))
    token_file = _config_text(config, "WHATSAPP_ACCESS_TOKEN_FILE")
    token_file_present = _token_file_present(token_file)
    access_token_present = token_value_present or token_file_present
    access_token_source = (
        "env"
        if token_value_present
        else "file"
        if token_file_present
        else "missing"
    )

    blockers: list[str] = []
    warnings: list[str] = []

    if mode == WhatsAppProviderMode.DISABLED:
        blockers.append("provider_mode_disabled")
    if not provider_egress_enabled:
        blockers.append("provider_egress_disabled")
    if not send_enabled:
        blockers.append("send_disabled")
    if not graph_api_url_present:
        blockers.append("missing_whatsapp_graph_api_url")
    if not phone_number_id_present:
        blockers.append("missing_whatsapp_phone_number_id")
    if not access_token_present:
        blockers.append("missing_whatsapp_access_token")
    if token_value_present:
        warnings.append("access_token_from_env")
    if token_file and not token_file_present:
        blockers.append("whatsapp_access_token_file_unavailable")

    live_ready = (
        mode in {
            WhatsAppProviderMode.SANDBOX_CANDIDATE,
            WhatsAppProviderMode.FUTURE_LIVE,
        }
        and provider_egress_enabled
        and send_enabled
        and graph_api_url_present
        and phone_number_id_present
        and access_token_present
        and "whatsapp_access_token_file_unavailable" not in blockers
    )

    return WhatsAppProviderReadiness(
        provider_mode=mode,
        provider_egress_enabled=provider_egress_enabled,
        send_enabled=send_enabled,
        graph_api_url_present=graph_api_url_present,
        phone_number_id_present=phone_number_id_present,
        access_token_present=access_token_present,
        access_token_source=access_token_source,
        dry_run_ready=True,
        live_ready=live_ready,
        blockers=_dedupe(blockers),
        warnings=_dedupe(warnings),
    )


def read_whatsapp_access_token(config: Mapping[str, Any]) -> str:
    token = _config_text(config, "WHATSAPP_ACCESS_TOKEN")
    if token:
        return token
    token_file = _config_text(config, "WHATSAPP_ACCESS_TOKEN_FILE")
    if token_file:
        return Path(token_file).read_text(encoding="utf-8").strip()
    return ""


def _provider_mode(value: str) -> WhatsAppProviderMode:
    try:
        return WhatsAppProviderMode(value or "disabled")
    except ValueError:
        return WhatsAppProviderMode.DISABLED


def _config_bool(config: Mapping[str, Any], key: str) -> bool:
    return _config_text(config, key).lower() in {"1", "true", "yes", "on"}


def _config_text(
    config: Mapping[str, Any],
    key: str,
    default: str = "",
) -> str:
    value = config.get(key, default)
    return "" if value is None else str(value).strip()


def _token_file_present(path: str) -> bool:
    return bool(path and Path(path).is_file())


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
