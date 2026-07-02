"""Do Not Call list checker.

Maintains an in-memory set of DNC numbers loaded from DB or file.
"""

from __future__ import annotations

from typing import Set


class DNCChecker:
    def __init__(self) -> None:
        self._dnc_numbers: Set[str] = set()

    def load_numbers(self, numbers: list[str]) -> None:
        self._dnc_numbers = set(numbers)

    def add_number(self, phone_e164: str) -> None:
        self._dnc_numbers.add(phone_e164)

    def remove_number(self, phone_e164: str) -> None:
        self._dnc_numbers.discard(phone_e164)

    def is_dnc(self, phone_e164: str) -> bool:
        return phone_e164 in self._dnc_numbers

    @property
    def count(self) -> int:
        return len(self._dnc_numbers)
