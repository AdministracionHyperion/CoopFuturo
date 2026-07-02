"""Inbound port: campaign management service interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Optional

from core.domain.entities.campaign import Campaign


class ICampaignService(ABC):
    @abstractmethod
    async def create_campaign(self, name: str, agent_id: str, target_calls: int = 0) -> Campaign:
        ...

    @abstractmethod
    async def start_campaign(self, campaign_id: str, contacts: AsyncIterator) -> None:
        ...

    @abstractmethod
    async def pause_campaign(self, campaign_id: str) -> None:
        ...

    @abstractmethod
    async def stop_campaign(self, campaign_id: str) -> None:
        ...

    @abstractmethod
    async def get_campaign(self, campaign_id: str) -> Optional[Campaign]:
        ...

    @abstractmethod
    async def list_campaigns(self) -> list[Campaign]:
        ...

    @abstractmethod
    def get_stats(self) -> Any:
        ...
