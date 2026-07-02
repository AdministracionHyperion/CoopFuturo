"""Static Number Rotation Adapter.

Fallback rotator used when the ASR microservice is unavailable or the
deployment has a single DDI to recycle. No Thompson Sampling, no
geo-matching — just returns the configured phone number on every call.

Activated by the container when ``NUMBER_ROTATION_MODE=static`` or when
``ASR_API_URL`` is empty. The sole purpose is to let a minimal deployment
(single DDI, demo VPS, local dev without the full ASR stack) dispatch
calls without crashing on ``ASR failed after 3 retries``.

Configuration (env):
    FALLBACK_DDI_PHONE_NUMBER_ID   ElevenLabs phone_number_id (required)
    FALLBACK_DDI_PHONE_NUMBER      E.164 display (optional, logs only)
"""

from __future__ import annotations

from typing import Optional

from core.domain.entities.ddi import DDI
from core.ports.outbound.i_number_rotation import (
    ASRSelectionResult,
    INumberRotation,
)


class StaticNumberRotationAdapter(INumberRotation):
    """Returns a single, pre-configured DDI for every request."""

    def __init__(
        self,
        phone_number_id: str,
        phone_number: str = "",
        provider: str = "elevenlabs",
    ) -> None:
        if not phone_number_id:
            raise ValueError(
                "StaticNumberRotationAdapter requires a non-empty "
                "phone_number_id (set FALLBACK_DDI_PHONE_NUMBER_ID)."
            )
        self._ddi = DDI(
            phone_number_id=phone_number_id,
            phone_number=phone_number,
            provider=provider,
            status="active",
            metadata={"source": "static_fallback"},
        )

    async def get_optimal_number(
        self,
        agent_id: str,
        destination: str,
        region: Optional[str] = None,
    ) -> ASRSelectionResult:
        # Ignore agent_id / destination / region — this rotator is
        # intentionally dumb. The real rotation lives in the ASR service.
        return ASRSelectionResult(
            ddi=self._ddi,
            jitter_ms=0,
            predicted_asr=0.0,
            selection_reason="static_fallback",
        )
