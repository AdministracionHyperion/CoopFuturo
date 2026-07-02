"""AdaptiveCPSController — PID para CPS adaptativo.

Objetivo: contactar exactamente N personas antes del cierre.
Si vamos lentos -> subir CPS. Si vamos rapido -> bajar CPS.
Si error rate sube -> bajar CPS automaticamente.

Sin ML. Matematica pura. Funciona sin datos historicos.
"""

from __future__ import annotations

from datetime import datetime

import pytz

from infrastructure.compliance.colombia_validator import COLOMBIA_SCHEDULE

COT = pytz.timezone("America/Bogota")


class AdaptiveCPSController:
    """PID controller para ajuste de CPS en tiempo real."""

    def __init__(self, target_calls: int, max_cps: float = 70.0, min_cps: float = 5.0):
        self._target = target_calls
        self._max_cps = max_cps
        self._min_cps = min_cps
        self._kp = 0.3
        self._ki = 0.05
        self._kd = 0.1
        self._integral = 0.0
        self._prev_error = 0.0
        self._last_cps = 35.0

    def compute_cps(
        self,
        calls_launched: int,
        calls_per_sec_actual: float,
        error_rate: float,
    ) -> float:
        """Calcula CPS recomendado para los proximos 60 segundos."""
        now = datetime.now(COT)
        schedule = COLOMBIA_SCHEDULE.get(now.weekday())
        if not schedule:
            return 0.0

        hours_remaining = max(0, schedule[1] - now.hour - now.minute / 60)
        secs_remaining = hours_remaining * 3600

        if secs_remaining <= 0:
            return 0.0

        remaining_calls = self._target - calls_launched
        if remaining_calls <= 0:
            return self._min_cps

        ideal_cps = remaining_calls / secs_remaining

        error = ideal_cps - calls_per_sec_actual
        self._integral += error * 60
        self._integral = max(-20, min(20, self._integral))
        derivative = (error - self._prev_error) / 60
        self._prev_error = error

        adjustment = (
            self._kp * error
            + self._ki * self._integral
            + self._kd * derivative
        )

        new_cps = self._last_cps + adjustment

        if error_rate > 0.20:
            new_cps *= 0.7
        elif error_rate > 0.10:
            new_cps *= 0.9

        new_cps = max(self._min_cps, min(self._max_cps, new_cps))
        self._last_cps = new_cps
        return new_cps

    def reset(self) -> None:
        self._integral = 0.0
        self._prev_error = 0.0
        self._last_cps = 35.0
