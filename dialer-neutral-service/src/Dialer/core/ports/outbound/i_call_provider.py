"""Interface for the outbound call provider (ElevenLabs)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class CallResult:
    success: bool
    conversation_id: Optional[str] = None
    sip_call_id: Optional[str] = None
    message: Optional[str] = None


class ICallProvider(ABC):
    @abstractmethod
    async def initiate_call(
        self,
        agent_id: str,
        phone_number_id: str,
        to_number: str,
        variables: Optional[dict[str, Any]] = None,
        custom_message: Optional[str] = None,
    ) -> CallResult:
        ...

    @abstractmethod
    async def get_agents(self) -> list[Any]:
        ...

    @abstractmethod
    async def get_phone_numbers(self) -> list[Any]:
        ...

    @abstractmethod
    async def import_phone_number(
        self,
        phone_number: str,
        label: str,
        outbound_trunk_config: Optional[dict] = None,
        inbound_trunk_config: Optional[dict] = None,
    ) -> Any:
        ...

    @abstractmethod
    async def get_conversation_data(self, conversation_id: str) -> dict[str, Any]:
        ...
