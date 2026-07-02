"""Backpressure controller — prevents queue overflow.

Monitors queue depth and signals when the system is overloaded.
"""

from __future__ import annotations

import asyncio


class BackpressureController:
    def __init__(self, max_queue_size: int = 50_000, high_watermark: float = 0.8):
        self._max = max_queue_size
        self._high_watermark = high_watermark
        self._current_depth = 0
        self._lock = asyncio.Lock()

    def update_depth(self, depth: int) -> None:
        self._current_depth = depth

    def is_overloaded(self) -> bool:
        return self._current_depth >= int(self._max * self._high_watermark)

    def is_critical(self) -> bool:
        return self._current_depth >= self._max

    @property
    def utilization(self) -> float:
        if self._max == 0:
            return 1.0
        return self._current_depth / self._max

    @property
    def current_depth(self) -> int:
        return self._current_depth

    @property
    def max_size(self) -> int:
        return self._max

    async def wait_for_capacity(self, poll_interval: float = 0.1) -> None:
        while self.is_overloaded():
            await asyncio.sleep(poll_interval)
