"""Health check completo para todas las dependencias del sistema."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)


@dataclass
class HealthResult:
    healthy: bool
    latency_ms: float = 0
    detail: str = ""
    error: str = ""


@dataclass
class HealthReport:
    healthy: bool
    checks: dict[str, HealthResult] = field(default_factory=dict)
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()


async def check_health(pool: Any = None, redis_client: Any = None) -> dict:
    """Health check basico (retrocompatible)."""
    db_ok = False
    redis_ok = False

    if pool:
        try:
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            db_ok = True
        except Exception:
            pass

    if redis_client:
        try:
            await redis_client.ping()
            redis_ok = True
        except Exception:
            pass

    status = "ok" if db_ok and redis_ok else "degraded"
    return {
        "status": status,
        "database": "ok" if db_ok else "error",
        "redis": "ok" if redis_ok else "error",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


class SystemHealthChecker:
    """Verificacion exhaustiva de TODAS las dependencias."""

    def __init__(
        self,
        elevenlabs_session: Any = None,
        elevenlabs_api_key: str = "",
        asr_session: Any = None,
        asr_url: str = "",
        postgres_pool: Any = None,
        redis_client: Any = None,
    ):
        self._11labs_session = elevenlabs_session
        self._11labs_key = elevenlabs_api_key
        self._asr_session = asr_session
        self._asr_url = asr_url
        self._db = postgres_pool
        self._redis = redis_client

    async def full_check(self) -> HealthReport:
        """Ejecuta health check en todas las dependencias en paralelo."""
        import asyncio

        checks = await asyncio.gather(
            self._check_elevenlabs(),
            self._check_asr(),
            self._check_postgres(),
            self._check_redis(),
            return_exceptions=True,
        )

        results = {}
        names = ["elevenlabs", "asr", "postgres", "redis"]
        for name, result in zip(names, checks):
            if isinstance(result, Exception):
                results[name] = HealthResult(healthy=False, error=str(result))
            else:
                results[name] = result

        all_healthy = all(r.healthy for r in results.values())
        return HealthReport(healthy=all_healthy, checks=results)

    async def _check_elevenlabs(self) -> HealthResult:
        if not self._11labs_session:
            return HealthResult(healthy=False, error="No session configured")
        try:
            start = time.monotonic()
            async with self._11labs_session.get(
                "https://api.elevenlabs.io/v1/convai/agents",
                headers={"xi-api-key": self._11labs_key},
                params={"page_size": 1},
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                latency = (time.monotonic() - start) * 1000
                data = await resp.json()
                agents = data.get("agents", [])
                return HealthResult(
                    healthy=resp.status < 400,
                    latency_ms=latency,
                    detail=f"HTTP {resp.status}, {len(agents)} agents",
                )
        except Exception as e:
            return HealthResult(healthy=False, error=str(e))

    async def _check_asr(self) -> HealthResult:
        if not self._asr_session or not self._asr_url:
            return HealthResult(healthy=False, error="No ASR configured")
        try:
            start = time.monotonic()
            async with self._asr_session.get(
                f"{self._asr_url}/health",
                timeout=aiohttp.ClientTimeout(total=2),
            ) as resp:
                latency = (time.monotonic() - start) * 1000
                return HealthResult(
                    healthy=resp.status < 400,
                    latency_ms=latency,
                    detail=f"HTTP {resp.status}",
                )
        except Exception as e:
            return HealthResult(healthy=False, error=str(e))

    async def _check_postgres(self) -> HealthResult:
        if not self._db:
            return HealthResult(healthy=False, error="No DB pool configured")
        try:
            start = time.monotonic()
            async with self._db.acquire() as conn:
                await conn.fetchval("SELECT 1")
            latency = (time.monotonic() - start) * 1000
            return HealthResult(healthy=True, latency_ms=latency)
        except Exception as e:
            return HealthResult(healthy=False, error=str(e))

    async def _check_redis(self) -> HealthResult:
        if not self._redis:
            return HealthResult(healthy=False, error="No Redis configured")
        try:
            start = time.monotonic()
            await self._redis.ping()
            latency = (time.monotonic() - start) * 1000
            return HealthResult(healthy=True, latency_ms=latency)
        except Exception as e:
            return HealthResult(healthy=False, error=str(e))
