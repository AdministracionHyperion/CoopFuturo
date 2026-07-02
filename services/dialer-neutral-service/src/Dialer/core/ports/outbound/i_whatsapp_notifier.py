"""Interface for outbound WhatsApp notifications."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class WhatsAppSendResult:
    success: bool
    provider_message_id: str | None = None
    provider_status_code: int | None = None
    provider_status_class: str = "not_sent"
    message: str | None = None
    raw_response: dict[str, Any] | None = None


class IWhatsAppNotifier(ABC):
    @abstractmethod
    async def send_text(
        self,
        *,
        to_number: str,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> WhatsAppSendResult:
        ...
