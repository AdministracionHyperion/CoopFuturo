"""ElevenLabs phone number repository con soporte VoIPCentral."""

from __future__ import annotations

import os
from typing import Any, Optional

import aiohttp


def build_voipcentral_trunk_config(
    sip_domain: str | None = None,
    sip_username: str | None = None,
    sip_password: str | None = None,
    sip_transport: str | None = None,
) -> dict[str, Any]:
    """Construye la config SIP trunk VoIPCentral para ElevenLabs."""
    domain = sip_domain or os.getenv("SIP_DOMAIN", "sip.voipcentral.net")
    user = sip_username or os.getenv("SIP_USERNAME", "")
    pwd = sip_password or os.getenv("SIP_PASSWORD", "")
    transport = sip_transport or os.getenv("SIP_TRANSPORT", "TCP")
    port = os.getenv("SIP_PORT", "5060")

    trunk = {
        "address": f"{domain}:{port}",
        "transport": transport.lower(),
    }
    if user:
        trunk["credentials"] = {"username": user, "password": pwd}
    return trunk


class ElevenLabsPhoneRepo:
    BASE_URL = "https://api.elevenlabs.io/v1"

    def __init__(self, api_key: str, session: aiohttp.ClientSession):
        self._api_key = api_key
        self._session = session
        self._headers = {"xi-api-key": api_key}

    async def list_phone_numbers(self) -> list[dict[str, Any]]:
        async with self._session.get(
            f"{self.BASE_URL}/convai/phone-numbers",
            headers=self._headers,
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def get_phone_number(self, phone_number_id: str) -> dict[str, Any]:
        async with self._session.get(
            f"{self.BASE_URL}/convai/phone-numbers/{phone_number_id}",
            headers=self._headers,
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def import_sip_number(
        self,
        phone_number: str,
        label: str,
        outbound_trunk_config: Optional[dict] = None,
        inbound_trunk_config: Optional[dict] = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "provider": "sip_trunk",
            "phone_number": phone_number,
            "label": label,
        }
        if outbound_trunk_config:
            payload["outbound_trunk_config"] = outbound_trunk_config
        if inbound_trunk_config:
            payload["inbound_trunk_config"] = inbound_trunk_config

        async with self._session.post(
            f"{self.BASE_URL}/convai/phone-numbers",
            json=payload,
            headers=self._headers,
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def import_voipcentral_number(
        self,
        phone_number: str,
        label: str,
        agent_id: str | None = None,
    ) -> dict[str, Any]:
        """Importa un numero VoIPCentral con configuracion SIP predeterminada."""
        trunk_config = build_voipcentral_trunk_config()
        return await self.import_sip_number(
            phone_number=phone_number,
            label=label,
            outbound_trunk_config=trunk_config,
            inbound_trunk_config=trunk_config,
        )
