"""Circuit breaker pattern — opens when error rate exceeds threshold.

Uses a sliding window of recent outcomes. Supports half-open recovery.
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from enum import Enum


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    def __init__(
        self,
        threshold: float = 0.15,
        window: int = 100,
        recovery_timeout: float = 30.0,
        half_open_max_calls: int = 5,
    ):
        self._threshold = threshold
        self._window_size = window
        self._recovery_timeout = recovery_timeout
        self._half_open_max = half_open_max_calls
        self._outcomes: deque[bool] = deque(maxlen=window)
        self._state = CircuitState.CLOSED
        self._opened_at: float = 0
        self._half_open_successes = 0
        self._lock = asyncio.Lock()

    def record_success(self) -> None:
        self._outcomes.append(True)
        if self._state == CircuitState.HALF_OPEN:
            self._half_open_successes += 1
            if self._half_open_successes >= self._half_open_max:
                self._state = CircuitState.CLOSED
                self._half_open_successes = 0

    def record_failure(self) -> None:
        self._outcomes.append(False)
        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.OPEN
            self._opened_at = time.monotonic()
            self._half_open_successes = 0
        elif self._state == CircuitState.CLOSED:
            if self._failure_rate >= self._threshold and len(self._outcomes) >= 10:
                self._state = CircuitState.OPEN
                self._opened_at = time.monotonic()

    def is_open(self) -> bool:
        if self._state == CircuitState.CLOSED:
            return False
        if self._state == CircuitState.OPEN:
            elapsed = time.monotonic() - self._opened_at
            if elapsed >= self._recovery_timeout:
                self._state = CircuitState.HALF_OPEN
                self._half_open_successes = 0
                return False
            return True
        return False

    @property
    def state(self) -> CircuitState:
        self.is_open()
        return self._state

    @property
    def _failure_rate(self) -> float:
        if not self._outcomes:
            return 0.0
        failures = sum(1 for o in self._outcomes if not o)
        return failures / len(self._outcomes)

    @property
    def failure_rate(self) -> float:
        return self._failure_rate

    def reset(self) -> None:
        self._outcomes.clear()
        self._state = CircuitState.CLOSED
        self._half_open_successes = 0
