"""ASR Number Rotation Adapter.

Consumes the ASR API (FastAPI service) for optimal DDI selection.
Real endpoint: POST /api/v1/asr/pool/get-phone-number
Body: { agent_id: str, region: str|null, destination_number: str|null }

The ASR already implements Thompson Sampling, anti-spam scoring,
geo-matching, warmup/cooldown, and load balancing internally.
This adapter ONLY consumes the endpoint asynchronously.

Features:
- aiohttp async session reuse
- Cache 100ms for identical concurrent requests
- Timeout 500ms max
- 3 retries with linear backoff
- Respects jitter_ms from ASR response
"""

from __future__ import annotations

import asyncio
import time
from typing import Optional

import aiohttp

from core.domain.entities.ddi import DDI
from core.ports.outbound.i_number_rotation import ASRSelectionResult, INumberRotation


class ASRUnavailableError(Exception):
    pass


class NoDDIsAvailableError(Exception):
    pass


class ASRNumberRotationAdapter(INumberRotation):
    def __init__(
        self,
        asr_url: str,
        session: aiohttp.ClientSession,
        timeout_ms: int = 500,
        max_retries: int = 3,
    ):
        self._url = asr_url.rstrip("/")
        self._session = session
        self._timeout = aiohttp.ClientTimeout(total=timeout_ms / 1000)
        self._max_retries = max_retries
        self._cache: dict[str, tuple[ASRSelectionResult, float]] = {}
        self._cache_ttl = 0.1

    async def get_optimal_number(
        self,
        agent_id: str,
        destination: str,
        region: Optional[str] = None,
    ) -> ASRSelectionResult:
        cache_key = f"{agent_id}:{destination[:6]}"
        if cache_key in self._cache:
            result, ts = self._cache[cache_key]
            if time.monotonic() - ts < self._cache_ttl:
                return result

        for attempt in range(self._max_retries):
            try:
                payload = {"agent_id": agent_id}
                if region:
                    payload["region"] = region
                if destination:
                    payload["destination_number"] = destination

                async with self._session.post(
                    f"{self._url}/api/v1/asr/pool/get-phone-number",
                    json=payload,
                    timeout=self._timeout,
                ) as resp:
                    if resp.status == 400:
                        body = await resp.json()
                        code = body.get("detail", {}).get("code", "")
                        if code == "NO_DDIS_AVAILABLE":
                            raise NoDDIsAvailableError(
                                body.get("detail", {}).get("detail", "No DDIs available")
                            )
                        raise ASRUnavailableError(f"ASR 400: {body}")

                    resp.raise_for_status()
                    data = await resp.json()

                    ddi = DDI(
                        phone_number_id=data["phone_number_id"],
                        phone_number=data.get("phone_number", ""),
                        provider="telyaco",
                        status=data.get("status", "active"),
                        metadata=data,
                    )

                    result = ASRSelectionResult(
                        ddi=ddi,
                        jitter_ms=data.get("jitter_ms", 0),
                        predicted_asr=data.get("predicted_asr", 0.0),
                        selection_reason=data.get("selection_reason", ""),
                    )

                    self._cache[cache_key] = (result, time.monotonic())
                    return result

            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                if attempt < self._max_retries - 1:
                    await asyncio.sleep(0.05 * (attempt + 1))
                else:
                    raise ASRUnavailableError(
                        f"ASR failed after {self._max_retries} retries: {e}"
                    )

        raise ASRUnavailableError("ASR exhausted all retries")
