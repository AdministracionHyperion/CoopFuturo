"""Inbound port: ML optimizer interface for recording outcomes."""

from __future__ import annotations

from abc import ABC, abstractmethod


class IMLOptimizer(ABC):
    @abstractmethod
    async def record_outcome(
        self,
        hour: int,
        weekday: int,
        status: str,
        duration: float,
        campaign_id: str,
    ) -> None:
        ...

    @abstractmethod
    async def get_predicted_contact_rate(self, hour: int, weekday: int) -> float:
        ...
