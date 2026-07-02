"""ElevenLabs agent repository — cached agent listing."""

from __future__ import annotations

from typing import Any, Optional

import aiohttp

from core.domain.entities.agent import Agent


class ElevenLabsAgentRepo:
    BASE_URL = "https://api.elevenlabs.io/v1"

    def __init__(self, api_key: str, session: aiohttp.ClientSession):
        self._api_key = api_key
        self._session = session
        self._headers = {"xi-api-key": api_key}
        self._cache: list[Agent] = []

    async def list_agents(self, force_refresh: bool = False) -> list[Agent]:
        if self._cache and not force_refresh:
            return self._cache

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

        self._cache = agents
        return agents

    async def get_agent(self, agent_id: str) -> dict[str, Any]:
        async with self._session.get(
            f"{self.BASE_URL}/convai/agents/{agent_id}",
            headers=self._headers,
        ) as resp:
            resp.raise_for_status()
            return await resp.json()
