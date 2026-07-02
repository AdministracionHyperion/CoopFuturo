"""Metadata-only sanitizer for synthetic post-call webhook payloads."""

from __future__ import annotations

import hashlib
from typing import Any

from .post_call_payload_sanitizer import sanitize_post_call_metadata_payload


def sanitize_post_call_webhook_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Return sanitized metadata for versioned webhook rehearsal evidence."""

    sanitized = sanitize_post_call_metadata_payload(payload)
    allowed = dict(sanitized["allowed_metadata"])

    event_id = payload.get("event_id")
    if isinstance(event_id, str) and event_id.strip():
        allowed["event_id_hash"] = _safe_hash(event_id)

    error_class = payload.get("error_class") or payload.get("sanitized_error_class")
    if isinstance(error_class, str) and error_class.strip():
        allowed["sanitized_error_class"] = error_class.strip()

    sanitized["allowed_metadata"] = allowed
    sanitized["webhook_policy"] = {
        "synthetic_only": True,
        "public_webhook_exposed": False,
        "signature_required": True,
        "replay_protection_required": True,
        "idempotency_key_required": True,
        "metadata_only": True,
    }
    return sanitized


def _safe_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]
