"""Dead Letter Queue — nunca perder una llamada fallida.

Las llamadas que fallan definitivamente (agotados reintentos, errores criticos)
van a la DLQ para revision manual o reintento posterior.
Redis LPUSH para velocidad, flush periodico a PostgreSQL para persistencia.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)


class DeadLetterQueue:
    """Cola de llamadas fallidas con persistencia a DB."""

    DLQ_KEY = "dialer:dlq"
    MAX_DLQ_SIZE = 100_000

    def __init__(self, redis_client: Any = None, repo: Any = None):
        self._redis = redis_client
        self._repo = repo
        self._local_buffer: list[dict] = []

    async def enqueue(self, call_id: str, reason: str, metadata: dict | None = None) -> None:
        """Agrega una llamada fallida a la DLQ."""
        entry = {
            "call_id": call_id,
            "reason": reason,
            "failed_at": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
            "attempts": (metadata or {}).get("attempts", 0),
        }

        if self._redis:
            await self._redis.lpush(self.DLQ_KEY, json.dumps(entry))
            await self._redis.ltrim(self.DLQ_KEY, 0, self.MAX_DLQ_SIZE - 1)
        else:
            self._local_buffer.append(entry)
            if len(self._local_buffer) > self.MAX_DLQ_SIZE:
                self._local_buffer = self._local_buffer[-self.MAX_DLQ_SIZE:]

        logger.warning("DLQ: call_id=%s reason=%s", call_id, reason)

    async def flush_to_db(self) -> int:
        """Persiste items de la DLQ a PostgreSQL. Retorna cantidad procesada."""
        items: list[dict] = []

        if self._redis:
            while True:
                item = await self._redis.rpop(self.DLQ_KEY)
                if not item:
                    break
                items.append(json.loads(item))
                if len(items) >= 500:
                    break
        else:
            items = self._local_buffer.copy()
            self._local_buffer.clear()

        if items and self._repo:
            try:
                await self._repo.save_dlq_batch(items)
                logger.info("DLQ flushed %d items to DB", len(items))
            except Exception:
                logger.exception("DLQ flush to DB failed, %d items lost", len(items))
                # Re-enqueue en caso de fallo
                for item in items:
                    if self._redis:
                        await self._redis.lpush(self.DLQ_KEY, json.dumps(item))

        return len(items)

    async def get_size(self) -> int:
        """Numero de items en la DLQ."""
        if self._redis:
            return await self._redis.llen(self.DLQ_KEY)
        return len(self._local_buffer)

    async def start_flush_loop(self, interval_sec: float = 300.0) -> None:
        """Flush periodico a DB cada 5 minutos."""
        while True:
            await asyncio.sleep(interval_sec)
            await self.flush_to_db()

    async def peek(self, count: int = 10) -> list[dict]:
        """Ver los ultimos items sin removerlos."""
        if self._redis:
            items = await self._redis.lrange(self.DLQ_KEY, 0, count - 1)
            return [json.loads(i) for i in items]
        return self._local_buffer[:count]
