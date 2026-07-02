"""Legal calling window value object."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True, slots=True)
class TimeWindow:
    start: time
    end: time

    def __post_init__(self) -> None:
        if self.start >= self.end:
            raise ValueError(
                f"start ({self.start}) must be before end ({self.end})"
            )

    def contains(self, t: time) -> bool:
        return self.start <= t < self.end

    @property
    def duration_hours(self) -> float:
        start_secs = self.start.hour * 3600 + self.start.minute * 60
        end_secs = self.end.hour * 3600 + self.end.minute * 60
        return (end_secs - start_secs) / 3600
