"""Stable request hashing helpers for idempotent internal contracts."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

_VOLATILE_KEYS = {
    "idempotencykey",
    "timestamp",
    "requesttimestamp",
    "correlationid",
    "requestid",
}


def _normalise_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())


def canonicalize_internal_hyperion_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a deterministic, non-volatile Hyperion request shape.

    The idempotency key identifies the operation; it is deliberately excluded
    from the request hash so header and body forms hash the same way. Generic
    request timestamps and correlation IDs are also omitted because they are
    transport metadata, not business intent.
    """
    if not isinstance(payload, dict):
        raise TypeError("payload must be a JSON object")
    return _canonicalize(payload)


def compute_request_hash(payload: dict[str, Any]) -> str:
    canonical = canonicalize_internal_hyperion_request(payload)
    encoded = json.dumps(
        canonical,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _canonicalize(value: Any) -> Any:
    if isinstance(value, dict):
        canonical: dict[str, Any] = {}
        for key in sorted(value):
            key_s = str(key)
            if _normalise_key(key_s) in _VOLATILE_KEYS:
                continue
            canonical[key_s] = _canonicalize(value[key])
        return canonical
    if isinstance(value, list):
        return [_canonicalize(item) for item in value]
    return value
