"""WhatsApp Cloud API notifier."""

from __future__ import annotations

from typing import Any

import aiohttp

from core.domain.notifications import prepare_whatsapp_text_message
from core.ports.outbound.i_whatsapp_notifier import (
    IWhatsAppNotifier,
    WhatsAppSendResult,
)


class WhatsAppProviderError(RuntimeError):
    """Raised when WhatsApp provider egress fails safely."""


class WhatsAppCloudNotifier(IWhatsAppNotifier):
    def __init__(
        self,
        *,
        access_token: str,
        phone_number_id: str,
        graph_api_url: str,
        session: aiohttp.ClientSession,
        timeout_seconds: int = 30,
    ) -> None:
        self._access_token = access_token
        self._phone_number_id = phone_number_id
        self._graph_api_url = graph_api_url.rstrip("/")
        self._session = session
        self._timeout_seconds = timeout_seconds

    async def send_text(
        self,
        *,
        to_number: str,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> WhatsAppSendResult:
        prepared = prepare_whatsapp_text_message(to_number=to_number, text=text)
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": prepared.to_number,
            "type": "text",
            "text": {
                "preview_url": False,
                "body": prepared.text,
            },
        }
        endpoint = f"{self._graph_api_url}/{self._phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }

        async with self._session.post(
            endpoint,
            json=payload,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=self._timeout_seconds),
        ) as response:
            body = await _safe_json(response)
            status_class = f"{response.status // 100}xx"
            if response.status >= 400:
                raise WhatsAppProviderError("whatsapp_provider_request_failed")
            message_id = _first_message_id(body)
            return WhatsAppSendResult(
                success=True,
                provider_message_id=message_id,
                provider_status_code=response.status,
                provider_status_class=status_class,
                message="sent",
                raw_response=body,
            )


async def _safe_json(response: aiohttp.ClientResponse) -> dict[str, Any]:
    try:
        body = await response.json(content_type=None)
    except Exception:  # noqa: BLE001
        return {}
    return body if isinstance(body, dict) else {}


def _first_message_id(body: dict[str, Any]) -> str | None:
    messages = body.get("messages")
    if not isinstance(messages, list) or not messages:
        return None
    first = messages[0]
    if not isinstance(first, dict):
        return None
    value = first.get("id")
    return value if isinstance(value, str) and value else None
