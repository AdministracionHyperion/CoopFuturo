"""Project-neutral internal WhatsApp notification contracts."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from adapters.primary.api.schemas.whatsapp_schemas import (
    WhatsAppBlockedResponse,
    WhatsAppMessageResponse,
    WhatsAppReadinessResponse,
    WhatsAppTextMessageRequest,
)
from core.domain.idempotency import IdempotencyKey
from core.domain.idempotency.request_hash import compute_request_hash
from core.domain.notifications import (
    WhatsAppMessageValidationError,
    prepare_whatsapp_text_message,
)
from core.domain.providers.whatsapp_readiness import (
    WhatsAppProviderReadiness,
    build_whatsapp_provider_readiness,
)
from core.domain.security.redaction import safe_provider_ref
from core.ports.outbound.i_whatsapp_notifier import IWhatsAppNotifier


router = APIRouter(
    prefix="/internal/dialer/whatsapp",
    tags=["internal"],
)

_whatsapp_notifier: IWhatsAppNotifier | None = None
_whatsapp_readiness: WhatsAppProviderReadiness = build_whatsapp_provider_readiness({})


@dataclass(frozen=True)
class _IdempotencyRecord:
    request_hash: str
    response: dict[str, Any]


_idempotency_records: dict[tuple[str, str], _IdempotencyRecord] = {}


def set_whatsapp_dependencies(
    notifier: IWhatsAppNotifier | None,
    readiness: WhatsAppProviderReadiness | None,
) -> None:
    global _whatsapp_notifier, _whatsapp_readiness
    _whatsapp_notifier = notifier
    _whatsapp_readiness = readiness or build_whatsapp_provider_readiness({})


def reset_internal_whatsapp_state_for_tests() -> None:
    global _whatsapp_notifier, _whatsapp_readiness
    _whatsapp_notifier = None
    _whatsapp_readiness = build_whatsapp_provider_readiness({})
    _idempotency_records.clear()


@router.get(
    "/readiness",
    response_model=WhatsAppReadinessResponse,
    summary="Report WhatsApp notification readiness gates",
)
async def whatsapp_readiness() -> WhatsAppReadinessResponse:
    return WhatsAppReadinessResponse(**_whatsapp_readiness.to_safe_dict())


@router.post(
    "/messages/dry-run",
    response_model=WhatsAppMessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Validate a WhatsApp text notification without provider egress",
)
async def whatsapp_message_dry_run(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> WhatsAppMessageResponse:
    raw, payload = await _parse_request(request)
    key = _extract_idempotency_key(idempotency_key, payload)
    prepared = _prepare_payload(payload)
    replay = _idempotency_replay(operation="dry-run", key=key, raw=raw)
    if replay:
        return WhatsAppMessageResponse(**replay)

    response = WhatsAppMessageResponse(
        status="dry_run_accepted",
        idempotency_key=key,
        notification_ref=_notification_ref("dryrun", key, raw),
        recipient_ref=prepared.recipient_ref,
        message_length=prepared.message_length,
        provider_egress=False,
        would_send_provider=False,
        blocked_reasons=[],
    )
    _idempotency_complete(operation="dry-run", key=key, raw=raw, response=response.model_dump())
    return response


@router.post(
    "/messages/send",
    response_model=WhatsAppMessageResponse,
    summary="Send a WhatsApp text notification when readiness gates allow it",
    responses={
        status.HTTP_403_FORBIDDEN: {"model": WhatsAppBlockedResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "WhatsApp notifier unavailable or provider error."
        },
    },
)
async def whatsapp_message_send(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> WhatsAppMessageResponse | JSONResponse:
    raw, payload = await _parse_request(request)
    key = _extract_idempotency_key(idempotency_key, payload)
    prepared = _prepare_payload(payload)
    replay = _idempotency_replay(operation="send", key=key, raw=raw)
    if replay:
        replayed = dict(replay)
        replayed["status"] = "replayed"
        return WhatsAppMessageResponse(**replayed)

    if not _whatsapp_readiness.live_ready:
        body = WhatsAppBlockedResponse(
            status="blocked",
            reason="whatsapp_provider_egress_disabled",
            provider_egress=False,
            would_send_provider=False,
            blockers=list(_whatsapp_readiness.blockers),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(),
        )

    if _whatsapp_notifier is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="whatsapp_notifier_unavailable",
        )

    try:
        result = await _whatsapp_notifier.send_text(
            to_number=prepared.to_number,
            text=prepared.text,
            metadata=payload.metadata,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="whatsapp_provider_error",
        ) from exc

    response = WhatsAppMessageResponse(
        status="sent",
        idempotency_key=key,
        notification_ref=_notification_ref("sent", key, raw),
        recipient_ref=prepared.recipient_ref,
        message_length=prepared.message_length,
        provider_egress=True,
        would_send_provider=True,
        provider_message_ref=(
            safe_provider_ref(result.provider_message_id)
            if result.provider_message_id
            else None
        ),
        provider_status_class=result.provider_status_class,
        blocked_reasons=[],
    )
    _idempotency_complete(operation="send", key=key, raw=raw, response=response.model_dump())
    return response


async def _parse_request(request: Request) -> tuple[dict[str, Any], WhatsAppTextMessageRequest]:
    try:
        raw = await request.json()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="invalid_json_body",
        ) from exc
    if not isinstance(raw, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="json_object_body_required",
        )
    try:
        payload = WhatsAppTextMessageRequest.model_validate(raw)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc
    if not payload.consent.granted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="consent.granted=true is required.",
        )
    return raw, payload


def _prepare_payload(payload: WhatsAppTextMessageRequest):
    try:
        return prepare_whatsapp_text_message(
            to_number=payload.to_number,
            text=payload.text,
        )
    except WhatsAppMessageValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


def _extract_idempotency_key(
    header_key: str | None,
    payload: WhatsAppTextMessageRequest,
) -> str:
    header_value = (header_key or "").strip()
    body_value = (payload.idempotency_key or "").strip()
    if header_value and body_value and header_value != body_value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key header and body idempotency_key must match.",
        )
    try:
        return IdempotencyKey.validate(header_value or body_value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


def _idempotency_replay(
    *,
    operation: str,
    key: str,
    raw: dict[str, Any],
) -> dict[str, Any] | None:
    record = _idempotency_records.get((operation, key))
    if record is None:
        return None
    if record.request_hash != compute_request_hash(raw):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="idempotency key already used for a different request",
        )
    return record.response


def _idempotency_complete(
    *,
    operation: str,
    key: str,
    raw: dict[str, Any],
    response: dict[str, Any],
) -> None:
    _idempotency_records[(operation, key)] = _IdempotencyRecord(
        request_hash=compute_request_hash(raw),
        response=response,
    )


def _notification_ref(prefix: str, key: str, raw: dict[str, Any]) -> str:
    return f"whatsapp_{prefix}_" + uuid.uuid5(
        uuid.NAMESPACE_URL,
        f"{key}:{compute_request_hash(raw)}",
    ).hex
