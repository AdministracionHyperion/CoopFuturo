"""ColombiaComplianceValidator — Ley 2300 de 2023 "Dejen de Fregar".

Una llamada fuera de ventana legal = denuncia ante SIC = multa.
Todo numero en Colombia opera en COT (UTC-5), sin horario de verano.

Horarios legales:
  Lunes a Viernes:  07:00 - 19:00 COT
  Sabados:          08:00 - 15:00 COT
  Domingos:         PROHIBIDO
  Festivos:         PROHIBIDO

Limite semanal: maximo 2 llamadas por numero por semana (Ley 2300).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

import holidays
import pytz

logger = logging.getLogger(__name__)

COT = pytz.timezone("America/Bogota")

COLOMBIA_SCHEDULE: dict[int, tuple[int, int] | None] = {
    0: (7, 19),   # Lunes
    1: (7, 19),   # Martes
    2: (7, 19),   # Miercoles
    3: (7, 19),   # Jueves
    4: (7, 19),   # Viernes
    5: (8, 15),   # Sabado
    6: None,      # Domingo — PROHIBIDO
}


class ColombiaComplianceValidator:
    """Validador de compliance para Colombia segun Ley 2300 de 2023."""

    def __init__(self, call_repo: Any = None, *, bypass: bool = False) -> None:
        self._repo = call_repo
        self._co_holidays = holidays.Colombia(years=range(2024, 2031))
        # ``bypass`` is ONLY honoured in dev / smoke tests. When True,
        # every call to ``is_callable_now`` short-circuits to OK. It
        # should NEVER be enabled in production -- violating Ley 2300
        # carries real fines.
        self._bypass = bypass
        if bypass:
            logger.warning(
                "ColombiaComplianceValidator bypass=ON -- skipping "
                "Ley 2300 schedule checks. Do NOT deploy like this."
            )

    def is_callable_now(self, phone: str) -> tuple[bool, str]:
        """Verifica si es legal llamar a este numero AHORA en Colombia.

        Retorna (puede_llamar, razon).
        Razones de bloqueo: 'holiday:<nombre>', 'sunday_prohibited',
        'out_of_hours:next=<iso>', 'no_window'.
        """
        if self._bypass:
            return True, "bypass_dev"

        now_col = datetime.now(COT)
        today = now_col.date()
        weekday = now_col.weekday()

        if today in self._co_holidays:
            holiday_name = self._co_holidays.get(today, "Festivo")
            return False, f"holiday:{holiday_name}"

        if weekday == 6:
            return False, "sunday_prohibited"

        window = COLOMBIA_SCHEDULE.get(weekday)
        if not window:
            return False, "no_window"

        start_h, end_h = window
        if not (start_h <= now_col.hour < end_h):
            next_open = self._get_next_open(now_col)
            return False, f"out_of_hours:next={next_open.isoformat()}"

        return True, "ok"

    async def check_weekly_limit(self, phone_e164: str) -> tuple[bool, int]:
        """Maximo 2 llamadas por numero por semana segun Ley 2300."""
        # The bypass flag is a single switch for ALL compliance
        # enforcement: bypassing the schedule but then still hitting
        # the weekly cap confused us during testing and the intent of
        # the flag (dev / smoke) is to short-circuit every Ley 2300
        # check. The startup WARNING makes this loud and clear.
        if self._bypass:
            return True, 0
        if self._repo is None:
            return True, 0
        count = await self._repo.count_calls_this_week(phone_e164)
        if count >= 2:
            return False, count
        return True, count

    def get_next_callable_window(self) -> datetime:
        """Calcula la proxima ventana legal para llamar."""
        now = datetime.now(COT)
        return self._get_next_open(now)

    def get_daily_operating_hours(self) -> float:
        """Horas operativas disponibles hoy."""
        now = datetime.now(COT)
        today = now.date()
        wd = now.weekday()

        if today in self._co_holidays or wd == 6:
            return 0.0

        window = COLOMBIA_SCHEDULE.get(wd)
        if not window:
            return 0.0
        return float(window[1] - window[0])

    def get_remaining_hours_today(self) -> float:
        """Horas operativas restantes hoy."""
        now = datetime.now(COT)
        today = now.date()
        wd = now.weekday()

        if today in self._co_holidays or wd == 6:
            return 0.0

        window = COLOMBIA_SCHEDULE.get(wd)
        if not window:
            return 0.0

        start_h, end_h = window
        if now.hour >= end_h:
            return 0.0
        if now.hour < start_h:
            return float(end_h - start_h)

        remaining = end_h - now.hour - now.minute / 60
        return max(0.0, remaining)

    def _get_next_open(self, dt: datetime) -> datetime:
        """Busca la proxima ventana legal (hasta 14 dias adelante)."""
        candidate = dt.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        for _ in range(14 * 24):
            if candidate.date() in self._co_holidays:
                candidate += timedelta(hours=1)
                continue
            wd = candidate.weekday()
            if wd == 6:
                candidate += timedelta(hours=1)
                continue
            window = COLOMBIA_SCHEDULE.get(wd)
            if window and window[0] <= candidate.hour < window[1]:
                return candidate
            candidate += timedelta(hours=1)
        return candidate

    def is_holiday(self, date_obj) -> bool:
        """Verifica si una fecha es festivo en Colombia."""
        return date_obj in self._co_holidays
