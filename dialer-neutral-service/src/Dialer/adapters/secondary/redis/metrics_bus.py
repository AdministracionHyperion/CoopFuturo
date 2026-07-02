"""Redis-backed metrics bus for real-time stats."""

from __future__ import annotations

from typing import Any

import redis.asyncio as redis

from core.ports.outbound.i_metrics_bus import IMetricsBus


class RedisMetricsBus(IMetricsBus):
    PREFIX = "dialer:metrics:"

    def __init__(self, redis_url: str, db: int = 1):
        self._redis = redis.from_url(redis_url, db=db, decode_responses=True)

    async def publish_metric(self, metric_name: str, value: Any) -> None:
        await self._redis.set(f"{self.PREFIX}{metric_name}", str(value))

    async def get_metric(self, metric_name: str) -> Any:
        return await self._redis.get(f"{self.PREFIX}{metric_name}")

    async def increment_counter(self, counter_name: str, amount: int = 1) -> None:
        await self._redis.incrby(f"{self.PREFIX}{counter_name}", amount)

    async def get_all_metrics(self) -> dict[str, str]:
        keys = []
        async for key in self._redis.scan_iter(f"{self.PREFIX}*"):
            keys.append(key)
        if not keys:
            return {}
        values = await self._redis.mget(keys)
        return {
            k.removeprefix(self.PREFIX): v
            for k, v in zip(keys, values)
            if v is not None
        }

    async def close(self) -> None:
        await self._redis.close()
