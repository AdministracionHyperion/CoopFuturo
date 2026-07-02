"""Sanitise webhook payloads before merging into persistent outcome_data."""

from __future__ import annotations

import re
from typing import Any

from core.domain.security.redaction import redact_sensitive


_ALLOWED_TOP_LEVEL = {
    "conversation_id",
    "status",
    "duration",
    "duration_sec",
    "call_duration_secs",
    "summary",
    "outcome",
    "safe_outcome",
    "storage_ref",
    "storage_refs",
    "internal_storage_ref",
    "amd",
    "handoff",
    "reason",
    "disposition",
    "event_type",
    "metadata",
}

_SENSITIVE_KEYS = {
    "rawpayload",
    "rawtranscript",
    "transcript",
    "audiob64",
    "audiourl",
    "recordingurl",
    "phone",
    "phonenumber",
    "tonumber",
    "fromnumber",
    "email",
    "documentnumber",
    "document",
    "token",
    "apikey",
    "secret",
    "password",
}

_SENSITIVE_VALUE_RE = re.compile(
    r"([^@\s]+@[^@\s]+\.[^@\s]+)|(\+\d[\d\s().-]{7,}\d)|(eyJ[A-Za-z0-9_-]{20,})"
)


def _normalise_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())


def _is_sensitive_key(key: str) -> bool:
    normalised = _normalise_key(key)
    return any(part in normalised for part in _SENSITIVE_KEYS)


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, dict):
        return _sanitize_mapping(value, allow_all=True)
    if isinstance(value, list):
        cleaned = [_sanitize_value(item) for item in value]
        return [item for item in cleaned if item is not None]
    if isinstance(value, str):
        if _SENSITIVE_VALUE_RE.search(value):
            return redact_sensitive(value)
        return value
    return value


def _sanitize_mapping(mapping: dict[str, Any], *, allow_all: bool) -> dict[str, Any]:
    safe: dict[str, Any] = {}
    for key, value in mapping.items():
        key_s = str(key)
        if _is_sensitive_key(key_s):
            continue
        if not allow_all and _normalise_key(key_s) not in _ALLOWED_TOP_LEVEL:
            continue
        cleaned = _sanitize_value(value)
        if cleaned is not None:
            safe[key_s] = cleaned
    return safe


def sanitize_post_call_outcome(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Return only fields safe to persist in calls.outcome_data."""

    if not payload:
        return {}
    return _sanitize_mapping(payload, allow_all=False)
