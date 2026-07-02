"""FastAPI routes for DDIs / phone numbers (/api/ddis/*).

DDIs are the SIP phone numbers registered in ElevenLabs that the dialer
rotates through. This router exposes:

    GET    /api/ddis/                → list all phone numbers
    GET    /api/ddis/{id}            → fetch one DDI
    POST   /api/ddis/                → import a SIP number (uses VoIPCentral
                                       credentials from env by default)
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Path, status

from adapters.primary.api.schemas.common import ErrorResponse
from adapters.primary.api.schemas.ddi_schemas import DDIImportRequest, DDIResponse
from core.domain.security.redaction import hash_phone, redact_sensitive

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/ddis",
    tags=["ddis"],
    responses={
        503: {"model": ErrorResponse, "description": "ElevenLabs not configured"},
        502: {"model": ErrorResponse, "description": "ElevenLabs upstream error"},
    },
)

_phone_repo: Any = None


def set_dependencies(phone_repo: Any) -> None:
    global _phone_repo
    _phone_repo = phone_repo


def _require_repo() -> Any:
    if not _phone_repo:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ElevenLabs phone repository is not available (missing API key?)",
        )
    return _phone_repo


def _to_response(d: dict) -> DDIResponse:
    """Map the raw ElevenLabs payload into our schema.

    ElevenLabs returns ``provider`` as ``sip_trunk`` / ``twilio``, keeps
    ``phone_number`` in E.164 and attaches the assigned ``assigned_agent``
    object. We flatten that.
    """
    assigned = d.get("assigned_agent") or {}
    return DDIResponse(
        phone_number_id=d.get("phone_number_id", ""),
        phone_number=d.get("phone_number", ""),
        label=d.get("label"),
        provider=d.get("provider", "unknown"),
        agent_id=assigned.get("agent_id") if isinstance(assigned, dict) else None,
        status=d.get("status", "active"),
        calls_today=d.get("calls_today", 0),
        calls_total=d.get("calls_total", 0),
        last_used_at=d.get("last_used_at"),
    )


@router.get("", include_in_schema=False)
@router.get(
    "/",
    response_model=list[DDIResponse],
    summary="List all DDIs registered in ElevenLabs",
    description=(
        "Returns every phone number currently available to the dialer. "
        "``calls_today`` and ``calls_total`` come from the DB when available "
        "— 0 otherwise."
    ),
)
async def list_ddis() -> list[DDIResponse]:
    repo = _require_repo()
    try:
        payload = await repo.list_phone_numbers()
    except Exception as e:  # noqa: BLE001
        logger.exception("Failed to list DDIs")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(e))

    if isinstance(payload, dict):
        payload = payload.get("phone_numbers", [])

    return [_to_response(d) for d in payload]


@router.get(
    "/{phone_number_id}",
    response_model=DDIResponse,
    summary="Fetch a single DDI",
    description=(
        "Returns the full ElevenLabs ``phone_number`` object for the "
        "given ``phnum_...`` id: phone number in E.164, provider "
        "(``sip_trunk`` or ``twilio``), label, assigned agent, inbound "
        "and outbound trunk configuration. Useful for the DDI detail "
        "pane in the UI and for operators verifying that a given DDI "
        "is actually wired to the expected agent in EL."
    ),
    responses={404: {"model": ErrorResponse, "description": "DDI not found"}},
)
async def get_ddi(
    phone_number_id: str = Path(..., description="ElevenLabs phone_number_id."),
) -> DDIResponse:
    repo = _require_repo()
    try:
        return _to_response(await repo.get_phone_number(phone_number_id))
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        code = (
            status.HTTP_404_NOT_FOUND
            if "404" in msg
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=msg)


@router.post("", include_in_schema=False)
@router.post(
    "/",
    response_model=DDIResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Import a SIP phone number into ElevenLabs",
    description=(
        "Registers a VoIPCentral (or custom SIP trunk) number with ElevenLabs "
        "so it can be used for outbound dialing. If ``outbound_trunk_config`` "
        "is not supplied, the server builds it from environment variables "
        "(``SIP_USERNAME``, ``SIP_PASSWORD``, ``SIP_DOMAIN``, ``SIP_TRANSPORT``)."
    ),
)
async def import_ddi(req: DDIImportRequest) -> DDIResponse:
    repo = _require_repo()
    try:
        if req.outbound_trunk_config or req.inbound_trunk_config:
            result = await repo.import_sip_number(
                phone_number=req.phone_number,
                label=req.label,
                outbound_trunk_config=req.outbound_trunk_config,
                inbound_trunk_config=req.inbound_trunk_config,
            )
        else:
            result = await repo.import_voipcentral_number(
                phone_number=req.phone_number,
                label=req.label,
                agent_id=req.agent_id,
            )
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to import DDI phone_hash=%s", hash_phone(req.phone_number))
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            detail=str(redact_sensitive(str(e))),
        )
    return _to_response(result)
