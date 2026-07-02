"""ElevenLabs Outbound Call Adapter via SIP Trunk.

Endpoint: POST https://api.elevenlabs.io/v1/convai/sip-trunk/outbound-call

Features:
- Connection pooling (aiohttp.ClientSession reusable)
- Retry with exponential backoff
- Rate limit awareness (429 handling)
- Paginated agent listing
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

import aiohttp
import backoff

from core.domain.entities.agent import Agent
from core.ports.outbound.i_call_provider import CallResult, ICallProvider


class ElevenLabsRateLimitError(Exception):
    pass


class ElevenLabsValidationError(Exception):
    pass


class ElevenLabsCallProvider(ICallProvider):
    BASE_URL = "https://api.elevenlabs.io/v1"

    def __init__(self, api_key: str, session: aiohttp.ClientSession):
        self._api_key = api_key
        self._session = session
        self._headers = {
            "xi-api-key": api_key,
            "Content-Type": "application/json",
        }

    # IMPORTANT: we DO NOT retry on ``asyncio.TimeoutError``. The POST to
    # ``/convai/sip-trunk/outbound-call`` is NOT idempotent: if the
    # request reaches ElevenLabs but our client gives up before reading
    # the response, EL has already *placed* a call through the SIP
    # trunk. A blind retry then places a SECOND call, and the callee
    # ends up with two phones ringing (we confirmed this empirically --
    # the user reported two simultaneous inbound calls and EL had
    # multiple ``conversation_id`` rows for one dispatch).
    #
    # Retries are still desirable for honest network glitches
    # (connection reset, DNS error, etc.) and for rate-limit 429s, so
    # we narrow the retry predicate to those cases only. We also push
    # the per-request timeout to 30 s because EL's SIP dial-out can
    # take that long when the downstream trunk is under load.
    @backoff.on_exception(
        backoff.expo,
        (aiohttp.ClientConnectionError, ElevenLabsRateLimitError),
        max_tries=3,
        max_time=15,
    )
    async def initiate_call(
        self,
        agent_id: str,
        phone_number_id: str,
        to_number: str,
        variables: Optional[dict[str, Any]] = None,
        custom_message: Optional[str] = None,
    ) -> CallResult:
        payload: dict[str, Any] = {
            "agent_id": agent_id,
            "agent_REDACTED": phone_number_id,
            "to_number": to_number,
        }

        init_data: dict[str, Any] = {}
        if variables:
            init_data["dynamic_variables"] = variables
        if custom_message:
            init_data["conversation_config_override"] = {
                "agent": {"first_message": custom_message}
            }
        if init_data:
            payload["conversation_initiation_client_data"] = init_data

        # 30s was too aggressive: EL's outbound-call endpoint is synchronous
        # and waits for the SIP trunk to ring -- during provider queueing or
        # when using a brand-new DDI it can easily take 40-50 s to return.
        # If we time out we still reached EL, so the conversation is created
        # but we've already marked the row as failed locally. Bump to 90 s
        # which is above every measured p99 so far.
        async with self._session.post(
            f"{self.BASE_URL}/convai/sip-trunk/outbound-call",
            json=payload,
            headers=self._headers,
            timeout=aiohttp.ClientTimeout(total=90),
        ) as resp:
            if resp.status == 429:
                raise ElevenLabsRateLimitError("Rate limited by ElevenLabs")
            if resp.status == 422:
                body = await resp.json()
                raise ElevenLabsValidationError(str(body))
            resp.raise_for_status()
            data = await resp.json()
            return CallResult(
                success=data.get("success", False),
                conversation_id=data.get("conversation_id"),
                sip_call_id=data.get("sip_call_id"),
                message=data.get("message"),
            )

    async def get_agents(self) -> list[Agent]:
        agents: list[Agent] = []
        cursor: Optional[str] = None

        while True:
            params: dict[str, Any] = {"page_size": 100}
            if cursor:
                params["cursor"] = cursor

            async with self._session.get(
                f"{self.BASE_URL}/convai/agents",
                headers=self._headers,
                params=params,
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
                for a in data.get("agents", []):
                    agents.append(Agent.from_dict(a))
                if not data.get("has_more", False):
                    break
                cursor = data.get("next_cursor")
                if not cursor:
                    break

        return agents

    async def get_phone_numbers(self) -> list[dict[str, Any]]:
        async with self._session.get(
            f"{self.BASE_URL}/convai/phone-numbers",
            headers=self._headers,
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def import_phone_number(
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

    async def get_conversation_data(self, conversation_id: str) -> dict[str, Any]:
        async with self._session.get(
            f"{self.BASE_URL}/convai/conversations/{conversation_id}",
            headers=self._headers,
        ) as resp:
            resp.raise_for_status()
            return await resp.json()
