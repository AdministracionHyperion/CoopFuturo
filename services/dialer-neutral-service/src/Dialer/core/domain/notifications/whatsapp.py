"""WhatsApp notification safety helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass

from core.domain.security.redaction import hash_phone


_RECIPIENT_RE = re.compile(r"^\+?[1-9]\d{7,14}$")
_NON_DIGIT_RE = re.compile(r"[^\d+]")
_MAX_TEXT_CHARS = 4096


class WhatsAppMessageValidationError(ValueError):
    """Raised when a WhatsApp notification request is unsafe or malformed."""


@dataclass(frozen=True, slots=True)
class PreparedWhatsAppTextMessage:
    to_number: str
    recipient_ref: str
    text: str
    message_length: int


def prepare_whatsapp_text_message(
    *,
    to_number: str,
    text: str,
) -> PreparedWhatsAppTextMessage:
    """Validate and normalize a text message without exposing recipient PII."""

    normalized = _normalize_recipient(to_number)
    cleaned_text = (text or "").strip()
    if not cleaned_text:
        raise WhatsAppMessageValidationError("message_text_required")
    if len(cleaned_text) > _MAX_TEXT_CHARS:
        raise WhatsAppMessageValidationError("message_text_too_long")

    return PreparedWhatsAppTextMessage(
        to_number=normalized,
        recipient_ref=hash_phone(f"+{normalized}"),
        text=cleaned_text,
        message_length=len(cleaned_text),
    )


def _normalize_recipient(value: str) -> str:
    raw = (value or "").strip()
    compact = _NON_DIGIT_RE.sub("", raw)
    if compact.startswith("+"):
        compact = compact[1:]
    if not _RECIPIENT_RE.match(compact):
        raise WhatsAppMessageValidationError("invalid_whatsapp_recipient")
    return compact
