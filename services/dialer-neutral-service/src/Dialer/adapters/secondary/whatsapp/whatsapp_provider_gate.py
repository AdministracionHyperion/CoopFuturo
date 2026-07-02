"""Readiness gate for WhatsApp provider egress."""

from __future__ import annotations

from typing import Any

from core.domain.providers.whatsapp_readiness import (
    WhatsAppProviderMode,
    WhatsAppProviderReadiness,
)
from core.ports.outbound.i_whatsapp_notifier import (
    IWhatsAppNotifier,
    WhatsAppSendResult,
)


class WhatsAppProviderGateError(RuntimeError):
    """Raised before WhatsApp provider egress can occur."""


class WhatsAppProviderGate(IWhatsAppNotifier):
    def __init__(
        self,
        notifier: IWhatsAppNotifier,
        readiness: WhatsAppProviderReadiness,
    ) -> None:
        self._notifier = notifier
        self._readiness = readiness

    @property
    def readiness(self) -> WhatsAppProviderReadiness:
        return self._readiness

    async def send_text(
        self,
        *,
        to_number: str,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> WhatsAppSendResult:
        self._raise_if_blocked()
        return await self._notifier.send_text(
            to_number=to_number,
            text=text,
            metadata=metadata,
        )

    def _raise_if_blocked(self) -> None:
        if provider_invocation_blockers(self._readiness):
            raise WhatsAppProviderGateError(
                "WhatsApp provider egress blocked by readiness gates"
            )


def provider_invocation_blockers(
    readiness: WhatsAppProviderReadiness,
) -> list[str]:
    blockers = list(readiness.blockers)
    if readiness.provider_mode == WhatsAppProviderMode.DISABLED:
        blockers.append("provider_mode_disabled")
    if not readiness.provider_egress_enabled:
        blockers.append("provider_egress_disabled")
    if not readiness.send_enabled:
        blockers.append("send_disabled")
    if not readiness.graph_api_url_present:
        blockers.append("missing_whatsapp_graph_api_url")
    if not readiness.phone_number_id_present:
        blockers.append("missing_whatsapp_phone_number_id")
    if not readiness.access_token_present:
        blockers.append("missing_whatsapp_access_token")
    if not readiness.live_ready:
        blockers.append("live_ready_false")
    return _dedupe(blockers)


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
