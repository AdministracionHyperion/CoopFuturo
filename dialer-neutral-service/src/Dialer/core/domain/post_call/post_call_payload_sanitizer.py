"""Metadata-only sanitizer for post-call provider payloads.

This sanitizer is intentionally stricter than the legacy outcome sanitizer:
it retains only allowlisted operational metadata and records which content or
sensitive fields were blocked.
"""

from __future__ import annotations

import re
from typing import Any

from core.domain.security.redaction import redact_sensitive


_ALLOWED_METADATA_KEYS = {
    "answered",
    "callattempted",
    "callcompleted",
    "callstatus",
    "conversationstatus",
    "completedat",
    "createdat",
    "duration",
    "durationms",
    "durationsec",
    "durationseconds",
    "durationsecs",
    "endreason",
    "endedat",
    "eventtype",
    "providerstatusclass",
    "sanitizederrorclass",
    "startedat",
    "status",
    "timestamp",
    "updatedat",
}

_CONTENT_KEY_MARKERS = {
    "analysis",
    "audio",
    "audiob64",
    "audiourl",
    "conversationtext",
    "fullaudio",
    "messages",
    "rawpayload",
    "rawtranscript",
    "recording",
    "recordingurl",
    "summary",
    "text",
    "transcript",
}

_SENSITIVE_KEY_MARKERS = {
    "agentid",
    "apikey",
    "api_key",
    "authorization",
    "callid",
    "conversationid",
    "ddi",
    "email",
    "fromnumber",
    "password",
    "phone",
    "phonenumber",
    "phonenumberid",
    "providerid",
    "sip",
    "secret",
    "token",
    "tonumber",
}

_PHONE_RE = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")
_PROVIDER_ID_RE = re.compile(r"\b(?:agent|phnum|conv)_[A-Za-z0-9]*\d[A-Za-z0-9]{7,}\b")
_API_KEY_RE = re.compile(r"\b(?:sk|xi|key)_[A-Za-z0-9_-]{16,}\b", re.IGNORECASE)


def sanitize_post_call_metadata_payload(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Return metadata-only evidence safe for versioned artifacts."""

    allowed: dict[str, Any] = {}
    blocked_content: set[str] = set()
    blocked_sensitive: set[str] = set()

    if payload:
        _walk_payload(payload, (), allowed, blocked_content, blocked_sensitive)

    return {
        "allowed_metadata": allowed,
        "blocked_content": sorted(blocked_content),
        "blocked_sensitive": sorted(blocked_sensitive),
        "policy": {
            "metadata_only": True,
            "transcript_allowed": False,
            "audio_allowed": False,
            "raw_payload_allowed": False,
            "summary_allowed": False,
            "analysis_allowed": False,
            "sanitized_values_only": True,
        },
    }


def _walk_payload(
    value: Any,
    path: tuple[str, ...],
    allowed: dict[str, Any],
    blocked_content: set[str],
    blocked_sensitive: set[str],
) -> None:
    if isinstance(value, dict):
        for key, nested in value.items():
            key_s = str(key)
            child_path = (*path, key_s)
            classification = _classify_key(key_s)
            if classification == "content":
                blocked_content.add(_format_path(child_path))
                continue
            if classification == "sensitive":
                blocked_sensitive.add(_format_path(child_path))
                continue
            _walk_payload(nested, child_path, allowed, blocked_content, blocked_sensitive)
        return

    if isinstance(value, list):
        if _path_allows_metadata(path):
            allowed[_safe_output_key(path)] = _sanitize_allowed_value(value)
        elif value:
            blocked_content.add(_format_path(path))
        return

    if _path_allows_metadata(path):
        cleaned = _sanitize_allowed_value(value)
        if _contains_sensitive_value(cleaned):
            blocked_sensitive.add(_format_path(path))
            return
        allowed[_safe_output_key(path)] = cleaned
    elif _contains_sensitive_value(value):
        blocked_sensitive.add(_format_path(path))


def _classify_key(key: str) -> str | None:
    normalised = _normalise_key(key)
    if any(marker in normalised for marker in _CONTENT_KEY_MARKERS):
        return "content"
    if any(marker.replace("_", "") in normalised for marker in _SENSITIVE_KEY_MARKERS):
        return "sensitive"
    return None


def _path_allows_metadata(path: tuple[str, ...]) -> bool:
    if not path:
        return False
    return _normalise_key(path[-1]) in _ALLOWED_METADATA_KEYS


def _sanitize_allowed_value(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        if isinstance(value, str) and not _contains_sensitive_value(value):
            return value
        return redact_sensitive(value)
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value if isinstance(item, (str, int, float, bool))]
    return redact_sensitive(value)


def _contains_sensitive_value(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_contains_sensitive_value(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_sensitive_value(item) for item in value)
    if not isinstance(value, str):
        return False
    return bool(_PHONE_RE.search(value) or _PROVIDER_ID_RE.search(value) or _API_KEY_RE.search(value))


def _safe_output_key(path: tuple[str, ...]) -> str:
    if len(path) >= 2 and _normalise_key(path[-2]) == "metadata":
        return str(path[-1])
    return "_".join(path)


def _format_path(path: tuple[str, ...]) -> str:
    return ".".join(path)


def _normalise_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())
