"""Redis-backed call queue for distributed dispatching."""

from __future__ import annotations

import json
from typing import Any, Optional

import redis.asyncio as redis


class CallQueue:
    QUEUE_KEY = "dialer:call_queue"

    def __init__(self, redis_url: str, db: int = 0):
        self._redis = redis.from_url(redis_url, db=db, decode_responses=True)

    async def enqueue(self, contact_data: dict[str, Any]) -> None:
        await self._redis.lpush(self.QUEUE_KEY, json.dumps(contact_data))

    async def dequeue(self, timeout: float = 1.0) -> Optional[dict[str, Any]]:
        result = await self._redis.brpop(self.QUEUE_KEY, timeout=timeout)
        if result:
            _, data = result
            return json.loads(data)
        return None

    async def size(self) -> int:
        return await self._redis.llen(self.QUEUE_KEY)

    async def clear(self) -> None:
        await self._redis.delete(self.QUEUE_KEY)

    async def close(self) -> None:
        await self._redis.close()
