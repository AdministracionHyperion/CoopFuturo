"""Alert manager — triggers alerts on critical conditions."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

logger = logging.getLogger(__name__)


@dataclass
class Alert:
    name: str
    severity: str
    message: str


class AlertManager:
    def __init__(self) -> None:
        self._handlers: list[Callable[[Alert], None]] = []

    def add_handler(self, handler: Callable[[Alert], None]) -> None:
        self._handlers.append(handler)

    def fire(self, alert: Alert) -> None:
        logger.warning("ALERT [%s] %s: %s", alert.severity, alert.name, alert.message)
        for handler in self._handlers:
            try:
                handler(alert)
            except Exception:
                logger.exception("Alert handler failed")

    def check_circuit_breaker(self, failure_rate: float, threshold: float) -> None:
        if failure_rate >= threshold:
            self.fire(Alert(
                name="circuit_breaker_open",
                severity="critical",
                message=f"Error rate {failure_rate:.1%} exceeds threshold {threshold:.1%}",
            ))

    def check_queue_depth(self, depth: int, max_depth: int) -> None:
        if depth >= max_depth * 0.9:
            self.fire(Alert(
                name="queue_near_capacity",
                severity="warning",
                message=f"Queue depth {depth:,} is near max {max_depth:,}",
            ))
