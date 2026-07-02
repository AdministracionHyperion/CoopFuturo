"""PII-safe redaction helpers for logs and metadata."""

from __future__ import annotations

import hashlib
import re
from typing import Any


_PHONE_VALUE_RE = re.compile(r"\+\d[\d\s().-]{7,}\d")
_EMAIL_VALUE_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_PROVIDER_REF_RE = re.compile(r"\b(?:agent|phnum)_[A-Za-z0-9]{6,}\b")

_SENSITIVE_KEY_PARTS = {
    "phone",
    "phonenumber",
    "tonumber",
    "fromnumber",
    "email",
    "document",
    "documentnumber",
    "cedula",
    "dni",
    "token",
    "apikey",
    "api_key",
    "secret",
    "password",
    "rawtranscript",
    "transcript",
    "audiourl",
    "audio_url",
    "recordingurl",
    "recording_url",
    "audiob64",
    "audio_b64",
}


def _normalise_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())


def _is_sensitive_key(key: str) -> bool:
    normalised = _normalise_key(key)
    return any(part.replace("_", "") in normalised for part in _SENSITIVE_KEY_PARTS)


def hash_phone(phone: str | None) -> str:
    """Return a stable non-reversible phone reference for logs."""

    raw = (phone or "").strip()
    if not raw:
        return "phone_sha256:empty"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"phone_sha256:{digest}"


def safe_provider_ref(ref: str | None) -> str:
    """Return provider IDs only as safe aliases or hashed references."""

    raw = (ref or "").strip()
    if not raw:
        return "provider_ref:empty"
    if raw.startswith(("alias:", "safe:", "internal:")):
        return raw
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    if raw.startswith("agent_"):
        return f"agent_ref:{digest}"
    if raw.startswith("phnum_"):
        return f"phone_number_ref:{digest}"
    if _PROVIDER_REF_RE.search(raw):
        return f"provider_ref:{digest}"
    return f"provider_ref:{digest}"


def redact_sensitive(value: Any) -> Any:
    """Recursively redact sensitive keys and obvious PII-bearing strings."""

    if isinstance(value, dict):
        return sanitize_log_metadata(value)
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_sensitive(item) for item in value)
    if not isinstance(value, str):
        return value

    redacted = _EMAIL_VALUE_RE.sub("[EMAIL_REDACTED]", value)
    redacted = _PHONE_VALUE_RE.sub(
        lambda match: f"[{hash_phone(match.group(0))}]",
        redacted,
    )
    redacted = _PROVIDER_REF_RE.sub(
        lambda match: f"[{safe_provider_ref(match.group(0))}]",
        redacted,
    )
    return redacted


def sanitize_log_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    """Return metadata safe to attach to structured logs."""

    safe: dict[str, Any] = {}
    for key, value in metadata.items():
        key_s = str(key)
        normalised = _normalise_key(key_s)
        if "agentid" in normalised or "phonenumberid" in normalised:
            safe[key_s] = safe_provider_ref(str(value))
        elif "phone" in normalised or normalised in {"tonumber", "fromnumber"}:
            safe[key_s] = hash_phone(str(value))
        elif _is_sensitive_key(key_s):
            safe[key_s] = "[REDACTED]"
        else:
            safe[key_s] = redact_sensitive(value)
    return safe
