"""Time slot + CPS configuration for ML scheduling."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time


@dataclass
class ScheduleSlot:
    hour: int
    base_cps: int
    predicted_cps: int = 0
    contact_rate: float = 0.0
    calls_in_slot: int = 0
    calls_answered: int = 0

    def __post_init__(self) -> None:
        if not 0 <= self.hour <= 23:
            raise ValueError(f"Hour must be 0-23, got {self.hour}")
        if self.base_cps < 0:
            raise ValueError(f"CPS must be non-negative, got {self.base_cps}")
        if self.predicted_cps == 0:
            self.predicted_cps = self.base_cps

    @property
    def effective_cps(self) -> int:
        return self.predicted_cps if self.predicted_cps > 0 else self.base_cps

    @property
    def slot_contact_rate(self) -> float:
        if self.calls_in_slot == 0:
            return 0.0
        return self.calls_answered / self.calls_in_slot

    @property
    def start_time(self) -> time:
        return time(hour=self.hour)

    @property
    def end_time(self) -> time:
        return time(hour=min(self.hour + 1, 23), minute=0 if self.hour < 23 else 59)
