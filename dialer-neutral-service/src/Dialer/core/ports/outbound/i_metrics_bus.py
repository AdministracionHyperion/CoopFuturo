"""Interface for metrics bus (Redis/Prometheus)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class IMetricsBus(ABC):
    @abstractmethod
    async def publish_metric(self, metric_name: str, value: Any) -> None:
        ...

    @abstractmethod
    async def get_metric(self, metric_name: str) -> Any:
        ...

    @abstractmethod
    async def increment_counter(self, counter_name: str, amount: int = 1) -> None:
        ...
