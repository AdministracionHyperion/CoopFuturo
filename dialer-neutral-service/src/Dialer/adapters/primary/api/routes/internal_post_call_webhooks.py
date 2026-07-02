"""Private/public post-call webhook endpoint for D02 staging.

The endpoint is deliberately disabled unless staging safety flags are explicit.
It accepts TEST_ONLY signed synthetic payloads for rehearsals, and can accept
real provider webhook payloads only when public metadata-only mode is enabled.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse

from core.domain.post_call import (
    InMemoryProviderWebhookEventStore,
    InMemoryWebhookIdempotencyStore,
    InMemoryWebhookReplayGuard,
    ProviderWebhookEventStore,
    ProviderWebhookEventStoreResult,
    ProviderWebhookEventType,
    normalise_provider_event_type,
    sanitize_post_call_webhook_payload,
    verify_synthetic_webhook_signature,
)


router = APIRouter(
    prefix="/internal/hyperion/webhooks",
    tags=["internal"],
)

_replay_guard = InMemoryWebhookReplayGuard()
_idempotency_store = InMemoryWebhookIdempotencyStore()
_provider_webhook_event_store: ProviderWebhookEventStore | None = None
_provider_webhook_event_pool: Any | None = None
_STAGING_ENVS = {"staging", "staging-dry-run", "test"}


def reset_private_post_call_webhook_state_for_tests() -> None:
    """Reset process-local stores used by endpoint tests and rehearsals."""

    global _provider_webhook_event_store
    _replay_guard.reset()
    _idempotency_store.reset()
    if isinstance(_provider_webhook_event_store, InMemoryProviderWebhookEventStore):
        _provider_webhook_event_store.reset()
    _provider_webhook_event_store = None


def set_provider_webhook_event_store_for_tests(
    store: ProviderWebhookEventStore | None,
) -> None:
    """Inject durable provider-event storage for endpoint tests/rehearsals."""

    global _provider_webhook_event_store
    _provider_webhook_event_store = store


async def configure_provider_webhook_event_store(
    config: dict[str, Any],
    db_pool: Any | None,
) -> None:
    """Wire durable provider-event storage when explicitly enabled."""

    global _provider_webhook_event_pool, _provider_webhook_event_store
    _provider_webhook_event_store = None
    _provider_webhook_event_pool = None
    if not _config_bool(config, "DIALER_PROVIDER_WEBHOOK_DURABLE_EVENTS_ENABLED"):
        return
    if db_pool is None:
        import asyncpg
        from adapters.secondary.postgres.db_connection import run_schema

        password = _read_config_secret(config)
        db_pool = await asyncpg.create_pool(
            host=_config_text_default(config, "DIALER_DB_HOST", "localhost"),
            port=int(_config_text_default(config, "DIALER_DB_PORT", "5432")),
            database=_config_text_default(config, "DIALER_DB_NAME", "dialer"),
            user=_config_text_default(config, "DIALER_DB_USER", "dialer"),
            password=password,
            min_size=int(_config_text_default(config, "DIALER_DB_POOL_MIN", "1")),
            max_size=int(_config_text_default(config, "DIALER_DB_POOL_MAX", "5")),
        )
        await run_schema(db_pool)
        _provider_webhook_event_pool = db_pool
    from adapters.secondary.postgres import PostgresProviderWebhookEventStore

    _provider_webhook_event_store = PostgresProviderWebhookEventStore(db_pool)


async def close_provider_webhook_event_store() -> None:
    """Clear provider-event storage references on shutdown."""

    global _provider_webhook_event_pool, _provider_webhook_event_store
    pool = _provider_webhook_event_pool
    _provider_webhook_event_store = None
    _provider_webhook_event_pool = None
    if pool is not None:
        await pool.close()


@router.post(
    "/elevenlabs/post-call",
    summary="Private synthetic ElevenLabs post-call webhook",
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_200_OK: {"description": "Idempotent replay response."},
        status.HTTP_202_ACCEPTED: {"description": "Synthetic event accepted."},
        status.HTTP_400_BAD_REQUEST: {"description": "Malformed synthetic event."},
        status.HTTP_401_UNAUTHORIZED: {"description": "Invalid synthetic signature."},
        status.HTTP_403_FORBIDDEN: {"description": "Synthetic staging mode disabled."},
        status.HTTP_409_CONFLICT: {"description": "Replay or idempotency conflict."},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "TEST_ONLY signing material is unavailable."
        },
    },
)
async def receive_private_synthetic_post_call_webhook(
    request: Request,
    elevenlabs_signature: str | None = Header(
        default=None,
        alias="ElevenLabs-Signature",
    ),
    x_hyperion_webhook_signature: str | None = Header(
        default=None,
        alias="X-Hyperion-Webhook-Signature",
    ),
    x_hyperion_webhook_timestamp: str | None = Header(
        default=None,
        alias="X-Hyperion-Webhook-Timestamp",
    ),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    x_hyperion_webhook_event_id: str | None = Header(
        default=None,
        alias="X-Hyperion-Webhook-Event-Id",
    ),
) -> JSONResponse:
    """Validate and sanitize one staging post-call webhook payload."""

    config = getattr(request.app.state, "runtime_config", None) or {}
    body = await request.body()
    payload = _parse_json_body(body)

    real_provider_webhook = bool((elevenlabs_signature or "").strip())
    if real_provider_webhook:
        public_webhook = _require_real_provider_webhook_mode(config)
        signing_material = _require_real_provider_signing_material(config)
        signature_header = elevenlabs_signature
    else:
        public_webhook = _require_synthetic_webhook_mode(config)
        signing_material = _require_test_only_signing_material(config)
        signature_header = _compose_signature_header(
            x_hyperion_webhook_signature,
            x_hyperion_webhook_timestamp,
        )

    signature = verify_synthetic_webhook_signature(
        body,
        signature_header,
        signing_material=signing_material,
    )
    if not signature.accepted:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=signature.reason,
        )

    if real_provider_webhook:
        event_id = _resolve_real_provider_event_id(
            header_value=x_hyperion_webhook_event_id,
            payload=payload,
        )
        provider_event_type = _resolve_real_provider_event_type(payload)
        safe_idempotency_key = _resolve_real_provider_idempotency_key(
            event_id=event_id,
            payload=payload,
        )
    else:
        provider_event_type = None
        event_id = _resolve_header_body_value(
            header_value=x_hyperion_webhook_event_id,
            payload=payload,
            payload_key="event_id",
            missing_reason="missing_event_id",
        )
        safe_idempotency_key = _resolve_header_body_value(
            header_value=idempotency_key,
            payload=payload,
            payload_key="idempotency_key",
            missing_reason="missing_idempotency_key",
        )

    effective_payload = dict(payload)
    effective_payload["event_id"] = event_id
    effective_payload["idempotency_key"] = safe_idempotency_key
    sanitized = sanitize_post_call_webhook_payload(effective_payload)
    sanitized["webhook_policy"] = dict(sanitized.get("webhook_policy") or {})
    sanitized["webhook_policy"]["synthetic_only"] = not real_provider_webhook
    sanitized["webhook_policy"]["real_provider_webhook_allowed"] = (
        real_provider_webhook
    )
    accepted_response = _response_body(
        status_value="accepted",
        reason="accepted",
        sanitized=sanitized,
        public_webhook=public_webhook,
        real_provider_webhook=real_provider_webhook,
    )

    if real_provider_webhook and _provider_webhook_event_store is not None:
        return await _record_durable_provider_event(
            event_id=event_id,
            idempotency_key=safe_idempotency_key,
            event_type=provider_event_type.value,
            effective_payload=effective_payload,
            accepted_response=accepted_response,
            sanitized=sanitized,
        )

    idem = _idempotency_store.claim(
        idempotency_key=safe_idempotency_key,
        request_payload=effective_payload,
        response=accepted_response,
    )
    if not idem.accepted:
        code = (
            status.HTTP_409_CONFLICT
            if idem.conflict
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=idem.reason)
    if idem.replayed:
        replayed = dict(idem.response or accepted_response)
        replayed["status"] = "replayed"
        replayed["reason"] = idem.reason
        return JSONResponse(status_code=status.HTTP_200_OK, content=replayed)

    replay = _replay_guard.claim_event(event_id)
    if not replay.accepted:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=replay.reason)

    success_status = (
        status.HTTP_200_OK
        if real_provider_webhook
        else status.HTTP_202_ACCEPTED
    )
    return JSONResponse(status_code=success_status, content=accepted_response)


async def _record_durable_provider_event(
    *,
    event_id: str,
    idempotency_key: str,
    event_type: str,
    effective_payload: dict[str, Any],
    accepted_response: dict[str, Any],
    sanitized: dict[str, Any],
) -> JSONResponse:
    store = _provider_webhook_event_store
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="provider_webhook_event_store_unavailable",
        )
    try:
        result = await store.record_event(
            event_id=event_id,
            idempotency_key=idempotency_key,
            event_type=event_type,
            request_payload=effective_payload,
            response=accepted_response,
            sanitized=sanitized,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="provider_webhook_event_store_error",
        ) from exc

    if result.conflict:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=result.reason)

    response_body = dict(result.response or accepted_response)
    if result.replayed:
        response_body["status"] = "replayed"
        response_body["reason"] = result.reason
    response_body["durable_event"] = _durable_event_summary(result)
    return JSONResponse(status_code=status.HTTP_200_OK, content=response_body)


def _durable_event_summary(result: ProviderWebhookEventStoreResult) -> dict[str, Any]:
    event = result.event
    return {
        "persisted": result.accepted and not result.conflict,
        "event_type": event.event_type if event else ProviderWebhookEventType.UNKNOWN.value,
        "processing_status": event.processing_status if event else "unknown",
        "replay_status": "replayed" if result.replayed else "not_replay",
        "idempotency_status": result.reason,
        "audit_record_created": result.audit_record_created,
        "raw_payload_persisted": False,
    }


def _require_synthetic_webhook_mode(config: dict[str, Any]) -> bool:
    _require_staging_environment(
        config,
        reason="private_webhook_staging_synthetic_mode_required",
    )
    if not _config_bool(config, "DIALER_WEBHOOK_STAGING_SYNTHETIC_ENABLED"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="private_webhook_staging_synthetic_disabled",
        )
    public_webhook = _config_bool(config, "DIALER_WEBHOOK_PUBLIC_ENABLED")
    if public_webhook:
        _require_public_metadata_only_safety(config)
    return public_webhook


def _require_real_provider_webhook_mode(config: dict[str, Any]) -> bool:
    _require_staging_environment(
        config,
        reason="real_provider_webhook_staging_mode_required",
    )
    if not _config_bool(config, "DIALER_WEBHOOK_PUBLIC_ENABLED"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="real_provider_webhook_public_route_required",
        )
    if not _config_bool(config, "DIALER_WEBHOOK_REAL_PROVIDER_ENABLED"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="real_provider_webhook_disabled",
        )
    _require_public_metadata_only_safety(config)
    return True


def _require_public_metadata_only_safety(config: dict[str, Any]) -> None:
    if not _config_bool(config, "WEBHOOK_METADATA_ONLY_MODE"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="metadata_only_mode_required",
        )
    enabled_flags = [
        ("TRANSCRIPT_QA_ENABLED", "transcript_qa_must_remain_disabled"),
        ("AUDIO_CAPTURE_ENABLED", "audio_capture_must_remain_disabled"),
        ("RAW_PAYLOAD_PERSISTENCE", "raw_payload_persistence_must_remain_disabled"),
        ("DIALER_PROVIDER_EGRESS_ENABLED", "provider_egress_must_remain_disabled"),
        ("DIALER_LIVE_DISPATCH_ENABLED", "live_dispatch_must_remain_disabled"),
    ]
    for key, reason in enabled_flags:
        if _config_bool(config, key):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)


def _require_private_synthetic_mode(config: dict[str, Any]) -> None:
    if _config_bool(config, "DIALER_WEBHOOK_PUBLIC_ENABLED"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="public_webhook_must_remain_disabled",
        )


def _require_test_only_signing_material(config: dict[str, Any]) -> str:
    signing_material = _config_text(
        config,
        "DIALER_WEBHOOK_TEST_ONLY_SIGNING_MATERIAL",
    )
    if "TEST_ONLY" not in signing_material.upper():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="test_only_signing_material_required",
        )
    return signing_material


def _require_real_provider_signing_material(config: dict[str, Any]) -> str:
    signing_material = _config_text(config, "ELEVENLABS_WEBHOOK_SECRET")
    if not signing_material:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="real_provider_webhook_secret_required",
        )
    if "TEST_ONLY" in signing_material.upper():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="real_provider_webhook_secret_must_not_be_test_only",
        )
    return signing_material


def _require_staging_environment(config: dict[str, Any], *, reason: str) -> None:
    env_name = _config_text(config, "APP_ENV").lower()
    if env_name not in _STAGING_ENVS and not env_name.startswith("staging"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=reason,
        )


def _compose_signature_header(signature: str | None, timestamp: str | None) -> str | None:
    signature_s = (signature or "").strip()
    timestamp_s = (timestamp or "").strip()
    if not signature_s:
        return None
    if signature_s.startswith("t="):
        return signature_s
    if not timestamp_s:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing_signature_timestamp",
        )
    if signature_s.startswith("v0="):
        return f"t={timestamp_s},{signature_s}"
    return f"t={timestamp_s},v0={signature_s}"


def _parse_json_body(body: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="invalid_json_body",
        ) from exc
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="json_object_body_required",
        )
    return payload


def _resolve_header_body_value(
    *,
    header_value: str | None,
    payload: dict[str, Any],
    payload_key: str,
    missing_reason: str,
) -> str:
    header_s = (header_value or "").strip()
    body_raw = payload.get(payload_key)
    body_s = body_raw.strip() if isinstance(body_raw, str) else ""
    if not header_s and not body_s:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=missing_reason)
    if header_s and body_s and header_s != body_s:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{payload_key}_header_body_mismatch",
        )
    return header_s or body_s


def _resolve_real_provider_event_id(
    *,
    header_value: str | None,
    payload: dict[str, Any],
) -> str:
    candidates = [
        header_value,
        _first_text(payload, ("event_id", "webhook_event_id", "id")),
        _first_text(payload, ("conversation_id", "call_id")),
        _first_text(payload.get("data"), ("event_id", "id", "conversation_id", "call_id")),
    ]
    source = next((item.strip() for item in candidates if isinstance(item, str) and item.strip()), "")
    if not source:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="missing_provider_event_reference",
        )
    return _safe_reference("elwh-event", source)


def _resolve_real_provider_idempotency_key(
    *,
    event_id: str,
    payload: dict[str, Any],
) -> str:
    event_type = _first_text(payload, ("event_type", "type"))
    if not event_type:
        event_type = _first_text(payload.get("data"), ("event_type", "type"))
    source = f"{event_id}:{event_type or 'post-call'}"
    return _safe_reference("elwh-idem", source)


def _resolve_real_provider_event_type(payload: dict[str, Any]) -> ProviderWebhookEventType:
    event_type = _first_text(payload, ("event_type", "type"))
    if not event_type:
        event_type = _first_text(payload.get("data"), ("event_type", "type"))
    normalised = normalise_provider_event_type(event_type)
    if normalised is not ProviderWebhookEventType.CALL_INITIATION_FAILURE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="unsupported_provider_event_type",
        )
    return normalised


def _first_text(value: Any, keys: tuple[str, ...]) -> str | None:
    if not isinstance(value, dict):
        return None
    for key in keys:
        raw = value.get(key)
        if isinstance(raw, str) and raw.strip():
            return raw
    return None


def _safe_reference(prefix: str, value: str) -> str:
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]
    return f"{prefix}-{digest}"


def _response_body(
    *,
    status_value: str,
    reason: str,
    sanitized: dict[str, Any],
    public_webhook: bool,
    real_provider_webhook: bool,
) -> dict[str, Any]:
    return {
        "status": status_value,
        "reason": reason,
        "synthetic": not real_provider_webhook,
        "private_endpoint": not public_webhook,
        "public_webhook": public_webhook,
        "real_provider_webhook": real_provider_webhook,
        "provider_egress": False,
        "live_calls": False,
        "sanitized": sanitized,
    }


def _config_bool(config: dict[str, Any], key: str) -> bool:
    value = config.get(key)
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _config_text(config: dict[str, Any], key: str) -> str:
    value = config.get(key)
    return "" if value is None else str(value).strip()


def _config_text_default(config: dict[str, Any], key: str, default: str) -> str:
    value = _config_text(config, key)
    return value or default


def _read_config_secret(config: dict[str, Any]) -> str:
    file_path = _config_text(config, "DIALER_DB_PASSWORD_FILE")
    if file_path:
        return Path(file_path).read_text(encoding="utf-8").strip()
    return _config_text(config, "DIALER_DB_PASSWORD")
