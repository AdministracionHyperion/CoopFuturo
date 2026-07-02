"""Inbound port: scheduler service interface."""

from __future__ import annotations

from abc import ABC, abstractmethod


class ISchedulerService(ABC):
    @abstractmethod
    def get_current_cps(self) -> int:
        ...

    @abstractmethod
    async def retrain(self) -> None:
        ...

    @abstractmethod
    async def start_retraining_loop(self) -> None:
        ...

    @abstractmethod
    def update_cps_override(self, cps: int) -> None:
        ...
