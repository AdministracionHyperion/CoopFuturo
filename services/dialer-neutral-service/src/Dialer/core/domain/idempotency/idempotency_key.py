"""Validation for caller-supplied idempotency keys."""

from __future__ import annotations

import re
from dataclasses import dataclass


class InvalidIdempotencyKeyError(ValueError):
    """Raised when an idempotency key is empty, unsafe, or PII-looking."""


_SAFE_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$")
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_E164_RE = re.compile(r"\+\d[\d\s().-]{7,}\d")
_LONG_DIGITS_RE = re.compile(r"\d{10,}")
_PII_WORD_RE = re.compile(
    r"(phone|telefono|email|document|documento|cedula|dni|token|secret|password)",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class IdempotencyKey:
    """A validated idempotency key safe to persist and log by reference."""

    value: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", self.validate(self.value))

    @staticmethod
    def validate(raw: str | None) -> str:
        key = (raw or "").strip()
        if not key:
            raise InvalidIdempotencyKeyError("idempotency key is required")
        if not _SAFE_KEY_RE.fullmatch(key):
            raise InvalidIdempotencyKeyError(
                "idempotency key must be 8-128 safe characters"
            )
        if (
            _EMAIL_RE.search(key)
            or _E164_RE.search(key)
            or _LONG_DIGITS_RE.search(key)
            or _PII_WORD_RE.search(key)
        ):
            raise InvalidIdempotencyKeyError(
                "idempotency key must not contain PII or secrets"
            )
        return key

    def __str__(self) -> str:
        return self.value
