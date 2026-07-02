"""Synthetic post-call webhook signature helpers.

These helpers model the production HMAC behavior with test-only inputs. They
do not expose a webhook endpoint and do not read real provider secrets.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass


DEFAULT_WEBHOOK_SIGNATURE_TOLERANCE_SECONDS = 300


@dataclass(frozen=True, slots=True)
class WebhookSignatureResult:
    accepted: bool
    reason: str


def build_synthetic_webhook_signature(
    body: bytes,
    *,
    signing_material: str,
    timestamp: int | None = None,
) -> str:
    """Return a test-only signature header for a raw JSON body."""

    ts = int(time.time()) if timestamp is None else timestamp
    digest = _digest(body, signing_material=signing_material, timestamp=ts)
    return f"t={ts},v0={digest}"


def verify_synthetic_webhook_signature(
    body: bytes,
    signature_header: str | None,
    *,
    signing_material: str,
    now: int | None = None,
    tolerance_seconds: int = DEFAULT_WEBHOOK_SIGNATURE_TOLERANCE_SECONDS,
) -> WebhookSignatureResult:
    """Validate a test-only HMAC signature without leaking signing material."""

    if not signature_header:
        return WebhookSignatureResult(False, "missing_signature")
    if not signing_material:
        return WebhookSignatureResult(False, "missing_signing_material")
    if tolerance_seconds <= 0:
        raise ValueError("tolerance_seconds must be positive")

    timestamp, digest = _parse_signature_header(signature_header)
    if timestamp is None or not digest:
        return WebhookSignatureResult(False, "malformed_signature")

    now_i = int(time.time()) if now is None else now
    if abs(now_i - timestamp) > tolerance_seconds:
        return WebhookSignatureResult(False, "stale_signature")

    expected = _digest(body, signing_material=signing_material, timestamp=timestamp)
    if not hmac.compare_digest(expected, digest):
        return WebhookSignatureResult(False, "invalid_signature")

    return WebhookSignatureResult(True, "signature_valid")


def _digest(body: bytes, *, signing_material: str, timestamp: int) -> str:
    signed_payload = f"{timestamp}.{body.decode('utf-8', errors='replace')}".encode(
        "utf-8"
    )
    return hmac.new(
        signing_material.encode("utf-8"), signed_payload, hashlib.sha256
    ).hexdigest()


def _parse_signature_header(header: str) -> tuple[int | None, str | None]:
    timestamp: int | None = None
    digest: str | None = None
    for part in header.split(","):
        item = part.strip()
        if item.startswith("t="):
            try:
                timestamp = int(item[2:])
            except ValueError:
                return None, None
        elif item.startswith("v0="):
            digest = item[3:]
    return timestamp, digest
