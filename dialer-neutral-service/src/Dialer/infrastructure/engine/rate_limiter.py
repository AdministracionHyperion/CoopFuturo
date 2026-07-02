"""Token bucket rate limiter — controls CPS exactly.

Thread-safe via asyncio.Lock. Reconfigurable at runtime without restart.
"""

from __future__ import annotations

import asyncio
import time


class TokenBucketRateLimiter:
    def __init__(self, rate: float, burst: float | None = None):
        self._rate = rate
        self._burst = burst if burst is not None else rate * 2
        self._tokens = self._burst
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self, tokens: float = 1.0) -> None:
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            self._tokens = min(self._burst, self._tokens + elapsed * self._rate)
            self._last_refill = now

            if self._tokens < tokens:
                wait = (tokens - self._tokens) / self._rate
                await asyncio.sleep(wait)
                self._tokens = 0
            else:
                self._tokens -= tokens

    def update_rate(self, new_rate: float) -> None:
        self._rate = new_rate
        self._burst = new_rate * 2

    @property
    def rate(self) -> float:
        return self._rate

    @property
    def burst(self) -> float:
        return self._burst
