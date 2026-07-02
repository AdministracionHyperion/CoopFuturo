"""Internal Hyperion call contracts.

These routes are intentionally separated from /api/demo and campaign start.
Dry-run validates the future live-call contract without provider egress.
Dispatch is present only as a blocked future contract.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import asyncpg
from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import ValidationError

from adapters.primary.api.schemas.hyperion_internal_schemas import (
    HyperionDispatchBlockedResponse,
    HyperionDryRunRequest,
    HyperionDryRunResponse,
    InternalEndpointReadinessResponse,
)
from core.domain.idempotency import (
    IdempotencyConflictError,
    IdempotencyKey,
    IdempotencyPolicy,
    IdempotencyStatus,
    InMemoryIdempotencyStore,
    InvalidIdempotencyKeyError,
)
from adapters.secondary.postgres import PostgresIdempotencyStore
from core.domain.runtime_readiness import build_internal_endpoint_readiness
from core.ports.i_idempotency_store import IIdempotencyStore


router = APIRouter(
    prefix="/internal/hyperion",
    tags=["internal"],
)

_FORBIDDEN_KEYS = {
    "phone",
    "phonenumber",
    "tonumber",
    "fromnumber",
    "agentid",
    "phonenumberid",
    "rawtranscript",
    "rawpayload",
    "audiourl",
    "recordingurl",
    "audiob64",
    "transcript",
    "transcripturl",
    "secret",
    "apikey",
    "token",
    "password",
}
_REAL_AGENT_ID_RE = re.compile(r"\bagent_[A-Za-z0-9]{12,}\b")
_REAL_PHONE_NUMBER_ID_RE = re.compile(r"\bphnum_[A-Za-z0-9]{12,}\b")
_E164_RE = re.compile(r"\+\d[\d\s().-]{7,}\d")
_policy = IdempotencyPolicy(ttl_seconds=24 * 60 * 60)
_idempotency_store: IIdempotencyStore = InMemoryIdempotencyStore()
_idempotency_pool: asyncpg.Pool | None = None


@dataclass(frozen=True)
class _IdempotencyDecision:
    scope: str
    key: str
    request_hash: str
    replay_response: dict[str, Any] | None = None


def reset_dry_run_idempotency_for_tests() -> None:
    reset_internal_hyperion_idempotency_for_tests()


def reset_internal_hyperion_idempotency_for_tests() -> None:
    global _idempotency_store, _idempotency_pool
    _idempotency_store = InMemoryIdempotencyStore()
    _idempotency_pool = None


def set_idempotency_store_for_tests(store: IIdempotencyStore) -> None:
    global _idempotency_store
    _idempotency_store = store


async def configure_internal_hyperion_idempotency_store(
    config: dict[str, Any],
) -> None:
    """Wire the internal idempotency store from sanitized runtime config.

    Memory remains the default for local tests and dry-run snapshots. Postgres
    requires a safe config reference plus an approved/applied migration status.
    Database credentials are read from runtime config or a password file and are
    never returned by readiness responses.
    """

    global _idempotency_store, _idempotency_pool

    await close_internal_hyperion_idempotency_store()
    readiness = build_internal_endpoint_readiness(config)
    if readiness.idempotency_store_mode != "postgres":
        _idempotency_store = InMemoryIdempotencyStore()
        return

    if not readiness.idempotency_ready:
        raise RuntimeError("Postgres idempotency requested but readiness is blocked")

    password = _read_config_secret(config)
    pool = await asyncpg.create_pool(
        host=_config_value(config, "DIALER_DB_HOST", "localhost"),
        port=int(_config_value(config, "DIALER_DB_PORT", "5432")),
        database=_config_value(config, "DIALER_DB_NAME", "dialer"),
        user=_config_value(config, "DIALER_DB_USER", "dialer"),
        password=password,
        min_size=int(_config_value(config, "DIALER_DB_POOL_MIN", "1")),
        max_size=int(_config_value(config, "DIALER_DB_POOL_MAX", "5")),
    )
    _idempotency_pool = pool
    _idempotency_store = PostgresIdempotencyStore(pool)


async def close_internal_hyperion_idempotency_store() -> None:
    global _idempotency_store, _idempotency_pool

    pool = _idempotency_pool
    _idempotency_pool = None
    _idempotency_store = InMemoryIdempotencyStore()
    if pool is not None:
        await pool.close()


def _config_value(config: dict[str, Any], key: str, default: str = "") -> str:
    value = config.get(key, default)
    return "" if value is None else str(value)


def _read_config_secret(config: dict[str, Any]) -> str:
    file_path = _config_value(config, "DIALER_DB_PASSWORD_FILE").strip()
    if file_path:
        password = Path(file_path).read_text(encoding="utf-8").strip()
    else:
        password = _config_value(config, "DIALER_DB_PASSWORD").strip()
    if not password:
        raise RuntimeError("DIALER_DB_PASSWORD_FILE or DIALER_DB_PASSWORD is required")
    return password


def _normalise_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())


def _iter_items(value: Any, path: str = "$"):
    if isinstance(value, dict):
        for key, item in value.items():
            key_s = str(key)
            current = f"{path}.{key_s}"
            yield current, key_s, item
            yield from _iter_items(item, current)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _iter_items(item, f"{path}[{index}]")


def _reject_forbidden_contract(raw: dict[str, Any]) -> None:
    for path, key, value in _iter_items(raw):
        if _normalise_key(key) in _FORBIDDEN_KEYS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Field {path} is not allowed in Hyperion internal payload.",
            )
        if isinstance(value, str):
            if (
                _REAL_AGENT_ID_RE.search(value)
                or _REAL_PHONE_NUMBER_ID_RE.search(value)
                or _E164_RE.search(value)
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Field {path} contains a live provider or phone reference.",
                )


def _parse_payload(raw: dict[str, Any]) -> HyperionDryRunRequest:
    try:
        payload = HyperionDryRunRequest.model_validate(raw)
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
    return payload


def _extract_idempotency_key(
    header_key: str | None,
    payload: HyperionDryRunRequest,
) -> str:
    header_value = (header_key or "").strip()
    body_value = (payload.idempotency_key or "").strip()
    if header_value and body_value and header_value != body_value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key header and body idempotency_key must match.",
        )
    raw_key = header_value or body_value
    try:
        return IdempotencyKey.validate(raw_key)
    except InvalidIdempotencyKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


async def _parse_internal_request(
    request: Request,
) -> tuple[dict[str, Any], HyperionDryRunRequest]:
    try:
        raw = await request.json()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="invalid json body",
        ) from exc
    if not isinstance(raw, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="json object body required",
        )

    _reject_forbidden_contract(raw)
    payload = _parse_payload(raw)
    return raw, payload


async def _claim_or_replay(
    *,
    raw: dict[str, Any],
    payload: HyperionDryRunRequest,
    header_key: str | None,
    operation: str,
) -> _IdempotencyDecision:
    key = _extract_idempotency_key(header_key, payload)
    scope = _policy.build_scope(
        "hyperion",
        payload.source,
        operation,
        payload.tenant_id,
    )
    request_hash = _policy.request_hash(raw)
    now = datetime.now(timezone.utc)

    existing = await _idempotency_store.find_existing(
        scope=scope,
        idempotency_key=key,
    )
    if existing and existing.expires_at > now:
        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="idempotency key already used for a different request",
            )
        if existing.status == IdempotencyStatus.COMPLETED and existing.response_json:
            return _IdempotencyDecision(
                scope=scope,
                key=key,
                request_hash=request_hash,
                replay_response=existing.response_json,
            )
        if existing.status == IdempotencyStatus.FAILED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="idempotent request previously failed",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="idempotent request is already in progress",
        )

    try:
        record = await _policy.claim_key(
            _idempotency_store,
            idempotency_key=key,
            scope=scope,
            request_payload=raw,
        )
    except IdempotencyConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if record.status == IdempotencyStatus.COMPLETED and record.response_json:
        return _IdempotencyDecision(
            scope=scope,
            key=key,
            request_hash=request_hash,
            replay_response=record.response_json,
        )
    return _IdempotencyDecision(
        scope=scope,
        key=key,
        request_hash=request_hash,
    )


@router.post(
    "/calls/dry-run",
    response_model=HyperionDryRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Validate the Hyperion internal single-call contract without dialing",
    description=(
        "Validates the future Hyperion single-call payload and idempotency key. "
        "It never calls ElevenLabs, never dials a number and never performs "
        "provider egress."
    ),
)
async def hyperion_call_dry_run(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> HyperionDryRunResponse:
    raw, payload = await _parse_internal_request(request)
    decision = await _claim_or_replay(
        raw=raw,
        payload=payload,
        header_key=idempotency_key,
        operation="dry-run",
    )
    if decision.replay_response:
        return HyperionDryRunResponse(**decision.replay_response)

    synthetic_id = "dryrun_" + uuid.uuid5(
        uuid.NAMESPACE_URL,
        f"{decision.scope}:{decision.key}:{decision.request_hash}",
    ).hex
    response = {
        "status": "dry_run_accepted",
        "idempotency_key": decision.key,
        "internal_call_id": synthetic_id,
        "blocked_reasons": [],
        "would_call_provider": False,
        "provider_egress": False,
    }
    await _idempotency_store.mark_completed(
        scope=decision.scope,
        idempotency_key=decision.key,
        response_json=response,
    )
    return HyperionDryRunResponse(**response)


@router.post(
    "/calls/dispatch",
    response_model=HyperionDispatchBlockedResponse,
    status_code=status.HTTP_403_FORBIDDEN,
    summary="Blocked future Hyperion live dispatch contract",
    description=(
        "Future-only contract. Live dispatch is deliberately disabled in the "
        "sanitized repo, so this endpoint never calls a provider."
    ),
)
async def hyperion_call_dispatch_blocked(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> HyperionDispatchBlockedResponse:
    raw, payload = await _parse_internal_request(request)
    decision = await _claim_or_replay(
        raw=raw,
        payload=payload,
        header_key=idempotency_key,
        operation="dispatch",
    )
    if decision.replay_response:
        return HyperionDispatchBlockedResponse(**decision.replay_response)

    response = {
        "status": "blocked",
        "reason": "live_dispatch_disabled",
        "provider_egress": False,
        "would_call_provider": False,
    }
    await _idempotency_store.mark_completed(
        scope=decision.scope,
        idempotency_key=decision.key,
        response_json=response,
    )
    return HyperionDispatchBlockedResponse(**response)


@router.get(
    "/readiness",
    response_model=InternalEndpointReadinessResponse,
    summary="Report internal Hyperion runtime readiness gates",
    description=(
        "Static readiness for sanitized internal Hyperion endpoints. It does "
        "not ping Postgres, call ElevenLabs, dial a number or perform provider "
        "egress."
    ),
)
async def hyperion_internal_readiness(
    request: Request,
) -> InternalEndpointReadinessResponse:
    runtime_config = getattr(request.app.state, "runtime_config", None)
    readiness = build_internal_endpoint_readiness(runtime_config)
    return InternalEndpointReadinessResponse(**readiness.to_safe_dict())
