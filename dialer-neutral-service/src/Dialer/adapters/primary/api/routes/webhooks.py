"""FastAPI webhook routes for post-call data collection.

These endpoints are hit by ElevenLabs (or any upstream conversational-AI
provider) once a call completes. The payload is accepted immediately
(``202``) and processed in the background so the provider does not block
waiting for GCS uploads or AMD classification.

Payload shape note
------------------
ElevenLabs' Conversational AI post-call webhook delivers a nested JSON
envelope of the form::

    {
        "type": "post_call_audio" | "post_call_transcription",
        "event_timestamp": <unix seconds>,
        "data": {
            "conversation_id": "...",
            "agent_id": "...",
            "agent_name": "...",
            "user_id": "<E.164 number>",
            "full_audio": "<base64 MP3>",          # audio event only
            "transcript": [...],                    # transcription event only
            "metadata": {...},
            ...
        }
    }

The Dialer accepts *both* the envelope above and a legacy flat shape
(``{conversation_id, audio_url, ...}``) so older integrations keep
working. ``_flatten_for_use_case`` is the single place where this
adaptation happens.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import time
from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from adapters.primary.api.schemas.common import MessageResponse
from adapters.primary.api.schemas.webhook_schemas import WebhookAcceptedResponse
from adapters.primary.api.security import is_production_environment
from core.domain.security.redaction import safe_provider_ref

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

_outcome_use_case: Any = None

# Tolerance window for the ``t=`` timestamp in the ElevenLabs-Signature
# header. Anything older is rejected to prevent replay attacks even if the
# HMAC itself is valid. 5 minutes is what EL uses in their own examples.
_SIG_MAX_AGE_SEC = 300


def _config_get(config: Mapping[str, Any] | None, key: str, default: str = "") -> str:
    if config is None:
        return os.getenv(key, default)
    value = config.get(key, default)
    return "" if value is None else str(value)


def require_webhook_secret_for_environment(
    config: Mapping[str, Any] | None = None,
) -> str | None:
    """Return the webhook secret or fail when production requires it."""

    secret = _config_get(config, "ELEVENLABS_WEBHOOK_SECRET").strip()
    if is_production_environment(config) and not secret:
        raise RuntimeError(
            "ELEVENLABS_WEBHOOK_SECRET is required when runtime environment is production."
        )
    return secret or None


def set_outcome_use_case(use_case: Any) -> None:
    global _outcome_use_case
    _outcome_use_case = use_case


def _verify_elevenlabs_signature(body: bytes, header: str, secret: str) -> bool:
    """Validate the ``ElevenLabs-Signature`` header.

    ElevenLabs signs post-call webhooks with an HMAC-SHA256 of
    ``f"{timestamp}.{raw_body}"`` using the workspace webhook secret.
    The signature header is formatted as::

        t=<unix_seconds>,v0=<hex_digest>

    Any of the following make this function return ``False``:
        * missing or empty header
        * malformed header (``t=`` or ``v0=`` absent)
        * timestamp older than ``_SIG_MAX_AGE_SEC`` (replay protection)
        * HMAC mismatch (constant-time compare via ``hmac.compare_digest``)

    The caller MUST raise 401 on a ``False`` result so EL retries or the
    operator notices tampering in the logs.
    """
    if not header or not secret:
        return False
    timestamp: str | None = None
    digest: str | None = None
    for part in header.split(","):
        part = part.strip()
        if part.startswith("t="):
            timestamp = part[2:]
        elif part.startswith("v0="):
            digest = part[3:]
    if not timestamp or not digest:
        return False
    try:
        ts_int = int(timestamp)
    except ValueError:
        return False
    if abs(time.time() - ts_int) > _SIG_MAX_AGE_SEC:
        logger.warning("Webhook signature timestamp out of tolerance: %s", ts_int)
        return False
    signed_payload = f"{timestamp}.{body.decode('utf-8', errors='replace')}".encode(
        "utf-8"
    )
    expected = hmac.new(
        secret.encode("utf-8"), signed_payload, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, digest)


def verify_webhook_signature_required(
    body: bytes,
    header: str,
    config: Mapping[str, Any] | None = None,
) -> bool:
    """Validate the signature when configured and require config in prod."""

    secret = require_webhook_secret_for_environment(config)
    if not secret:
        return True
    return _verify_elevenlabs_signature(body, header, secret)


def _require_valid_webhook_signature(request: Request, body: bytes) -> None:
    """Enforce webhook signing policy without leaking signature material."""

    runtime_config = getattr(request.app.state, "runtime_config", None)
    try:
        secret = require_webhook_secret_for_environment(runtime_config)
    except RuntimeError as exc:
        logger.error("Webhook rejected: signature secret is not configured for production")
        raise HTTPException(status_code=503, detail="webhook secret not configured") from exc

    if secret:
        sig_header = request.headers.get("elevenlabs-signature", "")
        if not _verify_elevenlabs_signature(body, sig_header, secret):
            logger.warning(
                "Webhook rejected: bad or missing signature (header_present=%s)",
                bool(sig_header),
            )
            raise HTTPException(status_code=401, detail="invalid signature")
    else:
        logger.warning(
            "ELEVENLABS_WEBHOOK_SECRET not set - webhook signature check is DISABLED. "
            "Never run like this in production."
        )


def _flatten_for_use_case(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalise EL's nested envelope into a flat dict the use case wants.

    Returns ``None`` as ``conversation_id`` if the payload shape is
    unrecognised -- the caller should then 400 so EL marks the delivery
    as failed and retries later.
    """
    if "data" in raw and isinstance(raw["data"], dict):
        # New EL envelope: {type, event_timestamp, data: {...}}
        event_type = raw.get("type") or ""
        data = raw["data"]
        out: dict[str, Any] = {
            "conversation_id": data.get("conversation_id"),
            "agent_id": data.get("agent_id"),
            "status": data.get("status") or data.get("conversation_status"),
            "metadata": data.get("metadata") or {},
            "transcript": data.get("transcript"),
            "summary": data.get("summary") or data.get("analysis", {}).get("summary"),
            "event_type": event_type,
        }
        if event_type == "post_call_audio":
            # ``full_audio`` is a base64-encoded MP3 (entire call).
            out["audio_b64"] = data.get("full_audio")
        else:
            # Transcription event -- no audio bytes, but EL may still put
            # a public audio URL in ``audio_url`` on some tiers.
            out["audio_url"] = data.get("audio_url")
        return out

    # Legacy flat shape -- leave as-is.
    return raw


@router.post(
    "/call-completed",
    response_model=WebhookAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Post-call webhook from ElevenLabs",
    description=(
        "Accept the post-call payload (transcript, audio, metadata) and "
        "schedule background processing: upload to GCS, AMD classification "
        "and persistence. The endpoint returns ``202 Accepted`` immediately; "
        "the actual outcome record is available via ``GET /api/calls/{id}``."
    ),
)
async def call_completed(
    request: Request, background_tasks: BackgroundTasks
) -> WebhookAcceptedResponse:
    # Read the raw body ONCE. We need the bytes intact to verify the HMAC
    # signature; parsing to JSON first and re-serialising would change the
    # byte sequence and break the hash.
    body_bytes = await request.body()

    # HMAC verification — only enforced when ELEVENLABS_WEBHOOK_SECRET is
    # configured. Missing secret means dev mode: we log a loud warning and
    # accept the payload, so the ngrok / local setup keeps working.
    runtime_config = getattr(request.app.state, "runtime_config", None)
    try:
        secret = require_webhook_secret_for_environment(runtime_config)
    except RuntimeError as exc:
        logger.error("Webhook rejected: signature secret is not configured for production")
        raise HTTPException(status_code=503, detail="webhook secret not configured") from exc
    if secret:
        sig_header = request.headers.get("elevenlabs-signature", "")
        if not _verify_elevenlabs_signature(body_bytes, sig_header, secret):
            logger.warning(
                "Webhook rejected: bad or missing signature (header_present=%s)",
                bool(sig_header),
            )
            raise HTTPException(status_code=401, detail="invalid signature")
    else:
        logger.warning(
            "ELEVENLABS_WEBHOOK_SECRET not set — webhook signature check is DISABLED. "
            "Never run like this in production."
        )

    try:
        import json as _json

        raw = _json.loads(body_bytes.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Webhook body was not valid JSON: %s", exc)
        raise HTTPException(status_code=400, detail="invalid json body")

    payload = _flatten_for_use_case(raw)
    conv_id = payload.get("conversation_id")
    if not conv_id:
        logger.warning(
            "Webhook missing conversation_id; raw top-level keys=%s",
            list(raw.keys())[:10] if isinstance(raw, dict) else type(raw),
        )
        raise HTTPException(status_code=400, detail="missing conversation_id")

    logger.info(
        "Webhook received: conversation_id=%s event=%s has_audio_b64=%s has_audio_url=%s",
        conv_id, payload.get("event_type"),
        bool(payload.get("audio_b64")), bool(payload.get("audio_url")),
    )

    if _outcome_use_case:
        background_tasks.add_task(_outcome_use_case.execute, payload)

    return WebhookAcceptedResponse(status="accepted", conversation_id=conv_id)


@router.post(
    "/call-status",
    response_model=MessageResponse,
    summary="Generic status update webhook",
    description=(
        "Best-effort ingest for upstream status updates (ringing, answered, "
        "etc.). Logged and returned ``200``. No persistence yet."
    ),
)
async def call_status_update(request: Request) -> MessageResponse:
    body_bytes = await request.body()
    _require_valid_webhook_signature(request, body_bytes)
    try:
        import json as _json

        body = _json.loads(body_bytes.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Status webhook body was not valid JSON: %s", exc)
        raise HTTPException(status_code=400, detail="invalid json body")
    conversation_id = body.get("conversation_id", "unknown")
    logger.info("Status update: %s", safe_provider_ref(str(conversation_id)))
    return MessageResponse(message="ok", data={"conversation_id": conversation_id})
