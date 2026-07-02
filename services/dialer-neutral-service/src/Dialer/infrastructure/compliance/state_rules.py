"""State-specific calling rules beyond federal TCPA."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StateRule:
    state: str
    start_hour: int
    end_hour: int
    weekend_start: int | None = None
    weekend_end: int | None = None
    sunday_allowed: bool = False
    notes: str = ""


ALL_STATE_RULES: dict[str, StateRule] = {
    "RI": StateRule("RI", 9, 18, 10, 17, notes="Rhode Island: stricter hours"),
    "KY": StateRule("KY", 10, 21, notes="Kentucky: starts at 10 AM"),
    "CT": StateRule("CT", 9, 21, notes="Connecticut: starts at 9 AM"),
    "FL": StateRule("FL", 8, 21),
    "CA": StateRule("CA", 8, 21),
    "TX": StateRule("TX", 8, 21),
    "NY": StateRule("NY", 8, 21),
    "GA": StateRule("GA", 8, 21),
    "OH": StateRule("OH", 8, 21),
    "PA": StateRule("PA", 8, 21),
    "IL": StateRule("IL", 8, 21),
}


def get_state_rule(state: str) -> StateRule | None:
    return ALL_STATE_RULES.get(state.upper())
