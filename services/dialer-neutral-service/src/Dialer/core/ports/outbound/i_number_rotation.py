"""Interface for the DDI number rotation service (ASR)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional

from core.domain.entities.ddi import DDI


@dataclass
class ASRSelectionResult:
    ddi: DDI
    jitter_ms: int = 0
    predicted_asr: float = 0.0
    selection_reason: str = ""


class INumberRotation(ABC):
    @abstractmethod
    async def get_optimal_number(
        self,
        agent_id: str,
        destination: str,
        region: Optional[str] = None,
    ) -> ASRSelectionResult:
        ...
