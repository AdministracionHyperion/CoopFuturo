"""HTTP client that posts call outcomes to the ASR microservice.

Called by ``RecordCallOutcomeUseCase`` at the tail end of the webhook
flow. The ASR's feedback endpoint is idempotent-ish (each POST appends
a row in ``call_feedback`` and atomically bumps Thompson counters), so
the worst case of a transient failure is one missing sample -- not a
corruption. That tradeoff is why this adapter:

    * does **not** retry on network errors (the Dialer has higher
      priority work to do than keeping a retry queue for a rotator that
      is presumably also being restarted),
    * does **not** raise on failure (the webhook path already returned
      ``202 Accepted`` to ElevenLabs; we can't un-accept it),
    * logs every failure at WARNING so Grafana can alert on a sudden
      spike of rotator unavailability.
"""

from __future__ import annotations

import logging
from typing import Optional

import aiohttp

from core.ports.outbound.i_feedback_publisher import (
    AMDLabel,
    IFeedbackPublisher,
    Outcome,
)

logger = logging.getLogger(__name__)


class ASRFeedbackPublisher(IFeedbackPublisher):
    def __init__(
        self,
        asr_url: str,
        session: aiohttp.ClientSession,
        timeout_ms: int = 2000,
    ) -> None:
        # Normalise once so we can format paths with a bare ``/``.
        self._url = asr_url.rstrip("/")
        self._session = session
        self._timeout = aiohttp.ClientTimeout(total=timeout_ms / 1000)

    async def publish(
        self,
        *,
        phone_number: str,
        agent_id: str,
        outcome: Outcome,
        destination: Optional[str] = None,
        amd_label: Optional[AMDLabel] = None,
        duration_sec: Optional[int] = None,
    ) -> None:
        payload: dict[str, object] = {
            "phone_number": phone_number,
            "agent_id": agent_id,
            "outcome": outcome,
        }
        # Emit only the fields we actually have. ``None`` would fail the
        # ASR's Pydantic ``extra="forbid"`` on some endpoints.
        if destination is not None:
            payload["destination"] = destination
        if amd_label is not None:
            payload["amd_label"] = amd_label
        if duration_sec is not None:
            payload["duration_sec"] = int(duration_sec)

        try:
            async with self._session.post(
                f"{self._url}/api/v1/asr/pool/feedback",
                json=payload,
                timeout=self._timeout,
            ) as resp:
                if resp.status >= 400:
                    body_preview = (await resp.text())[:200]
                    logger.warning(
                        "ASR feedback returned %d for phone=%s agent=%s outcome=%s :: %s",
                        resp.status, phone_number, agent_id, outcome, body_preview,
                    )
                    return
                # Success path -- we don't need the body, but draining
                # prevents connection-reuse gotchas with aiohttp.
                await resp.read()
        except Exception as exc:  # noqa: BLE001 -- truly best-effort
            logger.warning(
                "ASR feedback failed (%s): phone=%s agent=%s outcome=%s",
                exc, phone_number, agent_id, outcome,
            )
