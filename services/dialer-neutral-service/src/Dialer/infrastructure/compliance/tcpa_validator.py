"""TCPA compliance validator.

Federal: 8 AM - 9 PM in the recipient's local timezone.
State overrides: some states have stricter windows.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

import pytz

from .timezone_resolver import resolve_state, resolve_timezone

STATE_RULES: dict[str, dict[str, int]] = {
    "RI": {"start": 9, "end": 18, "weekend_start": 10, "weekend_end": 17},
    "KY": {"start": 10, "end": 21},
    "FL": {"start": 8, "end": 21},
    "CA": {"start": 8, "end": 21},
    "TX": {"start": 8, "end": 21},
    "NY": {"start": 8, "end": 21},
    "CT": {"start": 9, "end": 21},
    "MA": {"start": 8, "end": 21},
    "GA": {"start": 8, "end": 21},
    "OH": {"start": 8, "end": 21},
    "PA": {"start": 8, "end": 21},
    "IL": {"start": 8, "end": 21},
    "WA": {"start": 8, "end": 21},
    "OR": {"start": 8, "end": 21},
    "CO": {"start": 8, "end": 21},
}

FEDERAL_START = 8
FEDERAL_END = 21


class TCPAValidator:
    def is_callable_now(self, phone_e164: str) -> bool:
        tz = resolve_timezone(phone_e164)
        state = resolve_state(phone_e164)
        now_local = datetime.now(tz)

        if now_local.weekday() == 6:
            return False

        rules = STATE_RULES.get(state or "", {
            "start": FEDERAL_START,
            "end": FEDERAL_END,
        })

        start = rules.get("start", FEDERAL_START)
        end = rules.get("end", FEDERAL_END)

        if now_local.weekday() == 5:
            start = rules.get("weekend_start", start)
            end = rules.get("weekend_end", end)

        return start <= now_local.hour < end

    def get_next_callable_time(self, phone_e164: str) -> Optional[datetime]:
        tz = resolve_timezone(phone_e164)
        state = resolve_state(phone_e164)
        now_local = datetime.now(tz)

        rules = STATE_RULES.get(state or "", {
            "start": FEDERAL_START,
            "end": FEDERAL_END,
        })

        start = rules.get("start", FEDERAL_START)

        if now_local.hour >= rules.get("end", FEDERAL_END) or now_local.weekday() == 6:
            next_day = now_local.replace(hour=start, minute=0, second=0, microsecond=0)
            days_ahead = 1
            if now_local.weekday() == 5:
                days_ahead = 2
            elif now_local.weekday() == 6:
                days_ahead = 1
            from datetime import timedelta
            next_day += timedelta(days=days_ahead)
            return next_day

        if now_local.hour < start:
            return now_local.replace(hour=start, minute=0, second=0, microsecond=0)

        return now_local
