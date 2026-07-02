"""FastAPI routes for call records (/api/calls/*).

Read-only endpoints the frontend uses to power the call-log table, the
per-campaign drill-downs and the AMD audit view.

Routes:
    GET    /api/calls/               → paginated list with filters
    GET    /api/calls/{id}           → fetch one call
    GET    /api/calls/by-conversation/{conversation_id}
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Path, Query, status

from adapters.primary.api.schemas.call_schemas import (
    AMDClassification,
    CallResponse,
)
from adapters.primary.api.schemas.common import ErrorResponse, Page

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/calls",
    tags=["calls"],
    responses={
        503: {"model": ErrorResponse, "description": "Database not available"},
    },
)

_call_repo: Any = None


def set_dependencies(call_repo: Any) -> None:
    global _call_repo
    _call_repo = call_repo


def _require_repo() -> Any:
    if not _call_repo:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Call repository is not available — check DB connection",
        )
    return _call_repo


def _parse_iso(value: Any) -> Optional[datetime]:
    if value is None or isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def _coerce_jsonb(value: Any) -> Optional[dict]:
    """asyncpg returns JSONB as a str by default; parse it back to a dict.

    Returns ``None`` for null / empty / unparseable values so downstream
    Pydantic validation does not reject the response.
    """
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        return value
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8", errors="replace")
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else None
        except (ValueError, TypeError):
            return None
    return None


def _row_to_call_response(row: dict) -> CallResponse:
    """Map a DB row (from list_calls_paginated) to the API schema.

    The ``amd_*`` columns come from JSONB extraction in SQL. We coerce
    them back to typed fields. Missing AMD means the call was processed
    before AMD integration (or AMD was disabled).
    """
    amd = None
    if row.get("amd_label") is not None:
        try:
            amd = AMDClassification(
                label=int(row["amd_label"]),
                label_name=row.get("amd_label_name", ""),
                confidence=float(row["amd_confidence"]) if row.get("amd_confidence") else 0.0,
                rule_triggered=row.get("amd_rule_triggered") or None,
                was_fallback=str(row.get("amd_was_fallback", "false")).lower() == "true",
                latency_ms=(
                    float(row["amd_latency_ms"]) if row.get("amd_latency_ms") else None
                ),
                classified_at=_parse_iso(row.get("amd_classified_at")),
            )
        except (ValueError, TypeError) as e:
            logger.debug("Failed to parse AMD fields for call %s: %s", row.get("id"), e)
            amd = None

    # ``dict.get("key", default)`` returns the DEFAULT only when the key is
    # absent. A JOIN that yielded SQL NULL puts the key there with value None,
    # which then fails Pydantic's `str` validation. Guard every required
    # string field with `or ""` so legacy rows (pre-campaign, pre-agent,
    # etc.) don't crash the whole listing.
    return CallResponse(
        id=str(row["id"]),
        campaign_id=str(row.get("campaign_id") or ""),
        contact_id=int(row.get("contact_id") or 0),
        phone_to=row.get("phone_to") or "",
        agent_id=row.get("agent_id") or "",
        status=row.get("status") or "",
        ddi_number_id=row.get("ddi_number_id"),
        ddi_number=row.get("ddi_number"),
        conversation_id=row.get("conversation_id"),
        duration_sec=row.get("duration_sec"),
        initiated_at=row.get("initiated_at"),
        answered_at=row.get("answered_at"),
        completed_at=row.get("completed_at"),
        audio_gcs_url=row.get("audio_gcs_url"),
        transcript_gcs_url=row.get("transcript_gcs_url"),
        transcript_summary=row.get("transcript_summary"),
        amd=amd,
        outcome_data=_coerce_jsonb(row.get("outcome_data")),
    )


@router.get("", include_in_schema=False)
@router.get(
    "/",
    response_model=Page[CallResponse],
    summary="List calls with filters and pagination",
    description=(
        "Newest calls first. Filter by ``campaign_id``, ``status`` or ``amd_label`` "
        "(0=Human, 1=Machine, 2=Voicemail, 3=IVR, 4=SilenceTone). "
        "Page size capped at 500 to avoid blowing up the JSON response."
    ),
)
async def list_calls(
    limit: int = Query(50, ge=1, le=500, description="Page size."),
    offset: int = Query(0, ge=0, description="Zero-based offset."),
    campaign_id: Optional[str] = Query(None, description="Filter by campaign UUID."),
    call_status: Optional[str] = Query(
        None,
        alias="status",
        description="Filter by CallStatus ('answered', 'voicemail', 'no_answer', 'failed', ...).",
    ),
    amd_label: Optional[int] = Query(
        None, ge=0, le=4, description="Filter by AMD classification label."
    ),
) -> Page[CallResponse]:
    repo = _require_repo()
    rows, total = await repo.list_calls_paginated(
        limit=limit,
        offset=offset,
        campaign_id=campaign_id,
        call_status=call_status,
        amd_label=amd_label,
    )
    return Page[CallResponse](
        items=[_row_to_call_response(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/by-conversation/{conversation_id}",
    response_model=CallResponse,
    summary="Fetch a call by its ElevenLabs conversation_id",
    description=(
        "Looks up a call using ElevenLabs' ``conversation_id`` "
        "(``conv_xxxxx``) instead of our internal UUID. This is the path "
        "the post-call webhook uses to correlate its payload with an "
        "existing ``calls`` row, and it's also handy for operators "
        "debugging from ElevenLabs' own dashboard: copy the conv id, "
        "paste it here, get the full record with AMD classification."
    ),
    responses={404: {"model": ErrorResponse, "description": "Call not found"}},
)
async def get_call_by_conversation(
    conversation_id: str = Path(..., description="ElevenLabs conversation UUID."),
) -> CallResponse:
    repo = _require_repo()
    call = await repo.get_by_conversation_id(conversation_id)
    if not call:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No call found for conversation_id='{conversation_id}'",
        )
    # The Call entity carries AMD fields directly (populated by the use case).
    amd = None
    if call.amd_label is not None:
        amd = AMDClassification(
            label=call.amd_label,
            label_name=call.amd_label_name or "",
            confidence=call.amd_confidence or 0.0,
            rule_triggered=call.amd_rule_triggered,
            was_fallback=call.amd_was_fallback,
            latency_ms=call.amd_latency_ms,
            classified_at=call.amd_classified_at,
        )
    return CallResponse(
        id=call.id,
        campaign_id=call.campaign_id,
        contact_id=call.contact_id,
        phone_to=str(call.phone_to),
        agent_id=call.agent_id,
        status=call.status.value,
        ddi_number_id=call.ddi_number_id,
        ddi_number=call.ddi_number,
        conversation_id=call.conversation_id,
        duration_sec=call.duration_sec,
        initiated_at=call.initiated_at,
        answered_at=call.answered_at,
        completed_at=call.completed_at,
        audio_gcs_url=call.audio_gcs_url,
        transcript_gcs_url=call.transcript_gcs_url,
        transcript_summary=call.transcript_summary,
        amd=amd,
    )
