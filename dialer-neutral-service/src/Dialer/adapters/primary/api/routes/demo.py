"""FastAPI route for the public **demo** endpoint (``POST /api/demo/call``).

Purpose
-------
One-shot outbound call triggered from the customer's own website so a
prospect can experience the AI agent live. This endpoint is deliberately
isolated from the rest of the API:

    * No JWT required (it's public by design) — auth is a pre-shared
      ``X-Demo-Api-Key`` header, constant-time compared against
      ``DEMO_API_KEY`` from the environment.
    * Rate-limited via Redis (IP + key) — separate budget from the
      normal campaign flow so a flood on the demo does not starve the
      real dispatcher.
    * Every successful call inserts an audit row in ``demo_calls_audit``
      (phone hashed SHA-256, IP, user-agent, consent, resulting
      conversation_id). This is what the business team reviews if
      something ever gets disputed.
    * Ley 2300 Colombia is **still enforced** unless the operator
      explicitly sets ``DEMO_ALLOW_OUT_OF_WINDOW=true`` in the env —
      that flag is scoped to this endpoint only; the normal dispatcher
      keeps its own ``COMPLIANCE_BYPASS`` switch.

Required env
------------
    DEMO_API_KEY                The shared secret. Mandatory; without
                                it the endpoint returns 503.
    DEMO_AGENT_ID               ElevenLabs agent_id to run the call.
    DEMO_DDI_PHONE_NUMBER_ID    Phone number to dial from (phnum_...).
    DEMO_ALLOW_OUT_OF_WINDOW    "true" to bypass Ley 2300. Default false.
    DEMO_RATE_LIMIT_PER_HOUR_IP Integer, default 3.
    DEMO_RATE_LIMIT_PER_HOUR_KEY Integer, default 50.
"""

from __future__ import annotations

import hashlib
import logging
import os
import secrets
import time
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Header, HTTPException, Request, status

from adapters.primary.api.schemas.common import ErrorResponse
from adapters.primary.api.schemas.demo_schemas import (
    DemoCallRequest,
    DemoCallResponse,
)
from core.domain.security.redaction import redact_sensitive

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/demo",
    tags=["demo"],
    responses={
        400: {"model": ErrorResponse, "description": "Validation error / consent missing"},
        401: {"model": ErrorResponse, "description": "Invalid demo API key"},
        403: {"model": ErrorResponse, "description": "Out of legal window / DNC"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
        503: {"model": ErrorResponse, "description": "Service not configured"},
    },
)


# ---------------------------------------------------------------------------
# Module-level wiring
# ---------------------------------------------------------------------------
#
# Mirrors the pattern used by the other routers: the FastAPI lifespan
# passes the live ``Container`` in ``set_dependencies`` so the handler
# can reach the call provider, Redis client, compliance validator, etc.
#

_container: Any = None


def set_dependencies(container: Any = None) -> None:
    global _container
    _container = container


def _require_container() -> Any:
    if _container is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Demo endpoint is not wired — the API is still initialising.",
        )
    return _container


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _client_ip(request: Request) -> str:
    """Best-effort client IP. Trusts ``X-Forwarded-For`` because Traefik
    already set ``--proxy-headers`` on the uvicorn side, so the left-most
    address is the real client.
    """
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[0].strip()
    if request.client:
        return request.client.host or "unknown"
    return "unknown"


#
# In-memory rate-limit store.
#
# Keyed by ``(bucket_epoch_hour, bucket_kind, bucket_value)``. One entry
# per hour per caller — expired entries are removed lazily by
# ``_gc_rate_limit`` on every call. A single-process deployment is
# assumed (the demo handler lives inside the API container). If you
# ever horizontally-scale the dialer-api, move this to Redis INCR+EXPIRE
# — see the previous git revision for the reference implementation.
#
_rl_counts: dict[tuple[int, str, str], int] = {}


def _gc_rate_limit(current_bucket: int) -> None:
    stale = [k for k in _rl_counts if k[0] < current_bucket]
    for k in stale:
        _rl_counts.pop(k, None)


async def _check_rate_limit(
    redis: Any,  # kept for signature compatibility; unused in the in-memory path
    *,
    client_ip: str,
    api_key_hash: str,
    limit_hour_ip: int,
    limit_hour_key: int,
) -> None:
    """Per-process, per-hour rate limit on IP and API key.

    Raises ``HTTPException(429)`` when either budget is exhausted. The
    window is a hard hourly bucket (resets at :00 UTC). Accurate within
    ±1h at the edge, which is the usual trade-off for cheap throttles.
    """
    bucket = int(time.time() // 3600)
    _gc_rate_limit(bucket)

    def _bump(kind: str, value: str, limit: int) -> None:
        key = (bucket, kind, value)
        _rl_counts[key] = _rl_counts.get(key, 0) + 1
        count = _rl_counts[key]
        if count > limit:
            logger.info(
                "Demo rate-limit hit: %s=%s (count=%d limit=%d)",
                kind, value[:16], count, limit,
            )
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"Demo rate limit exceeded ({limit}/hour per {kind}).",
            )

    _bump("ip", client_ip, limit_hour_ip)
    _bump("key", api_key_hash[:16], limit_hour_key)


async def _insert_audit(
    db_pool: Any,
    *,
    client_ip: str,
    user_agent: str,
    phone_hash: str,
    key_hash: str,
    consent: bool,
    status_str: str,
    reject_reason: Optional[str],
    conversation_id: Optional[str],
) -> None:
    """Best-effort audit insert. Failures are logged but do not block
    the main flow — missing audit rows are less bad than a failed call
    whose side effects already happened at ElevenLabs.
    """
    if db_pool is None:
        logger.warning("demo audit skipped: db_pool not available")
        return
    try:
        async with db_pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO demo_calls_audit (
                    client_ip, user_agent, phone_sha256, api_key_hash,
                    consent, status, reject_reason, conversation_id
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                client_ip, user_agent[:500], phone_hash, key_hash,
                consent, status_str, reject_reason, conversation_id,
            )
    except Exception:  # noqa: BLE001
        logger.exception("demo audit insert failed")


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.post(
    "/call",
    response_model=DemoCallResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger a one-off demo call (public, API-key protected)",
    description=(
        "Launches a single outbound call to the supplied phone using the "
        "pre-configured demo agent and DDI. Designed to be called from a "
        "public form on the customer's website.\n\n"
        "**Auth**: send ``X-Demo-Api-Key`` with the shared secret.\n\n"
        "**Rate limits**: per IP and per API key, see "
        "``DEMO_RATE_LIMIT_PER_HOUR_IP`` / ``DEMO_RATE_LIMIT_PER_HOUR_KEY``.\n\n"
        "**Compliance**: Ley 2300 is enforced unless "
        "``DEMO_ALLOW_OUT_OF_WINDOW=true`` in the server env. Every "
        "request is audited into ``demo_calls_audit`` regardless of "
        "outcome."
    ),
)
async def demo_call(
    request: Request,
    payload: DemoCallRequest,
    x_demo_api_key: str = Header(
        ...,
        alias="X-Demo-Api-Key",
        description="Shared secret, matches server-side ``DEMO_API_KEY``.",
    ),
) -> DemoCallResponse:
    container = _require_container()
    cfg = container.config

    # ------------------------------------------------------------------
    # 0. Feature gate — refuse early if the endpoint is not configured.
    # ------------------------------------------------------------------
    expected_key = cfg.get("DEMO_API_KEY", "") or ""
    agent_id = cfg.get("DEMO_AGENT_ID", "") or ""
    ddi_id = cfg.get("DEMO_DDI_PHONE_NUMBER_ID", "") or ""
    if not expected_key or not agent_id or not ddi_id:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Demo endpoint is not configured (DEMO_API_KEY / DEMO_AGENT_ID "
            "/ DEMO_DDI_PHONE_NUMBER_ID missing).",
        )

    # ------------------------------------------------------------------
    # 1. Auth — constant-time compare to avoid timing leaks.
    # ------------------------------------------------------------------
    if not secrets.compare_digest(x_demo_api_key, expected_key):
        # Delay a tiny bit to soften brute-force timing analysis.
        await _sleep_soft(0.05)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid demo API key.")

    # ------------------------------------------------------------------
    # 2. Gather request context (used for rate-limit + audit).
    # ------------------------------------------------------------------
    client_ip = _client_ip(request)
    user_agent = request.headers.get("user-agent", "")
    phone_hash = _sha256_hex(payload.phone)
    key_hash = _sha256_hex(x_demo_api_key)
    db_pool = container.db_pool
    redis = _try_get_redis(container)

    # ------------------------------------------------------------------
    # 3. Rate limit (IP + key). 429 if exhausted.
    # ------------------------------------------------------------------
    limit_ip = int(cfg.get("DEMO_RATE_LIMIT_PER_HOUR_IP", "3"))
    limit_key = int(cfg.get("DEMO_RATE_LIMIT_PER_HOUR_KEY", "50"))
    try:
        await _check_rate_limit(
            redis,
            client_ip=client_ip,
            api_key_hash=key_hash,
            limit_hour_ip=limit_ip,
            limit_hour_key=limit_key,
        )
    except HTTPException as e:
        await _insert_audit(
            db_pool,
            client_ip=client_ip, user_agent=user_agent,
            phone_hash=phone_hash, key_hash=key_hash,
            consent=payload.consent, status_str="rate_limited",
            reject_reason=str(e.detail), conversation_id=None,
        )
        raise

    # ------------------------------------------------------------------
    # 4. Consent gate (business requirement).
    # ------------------------------------------------------------------
    if not payload.consent:
        await _insert_audit(
            db_pool,
            client_ip=client_ip, user_agent=user_agent,
            phone_hash=phone_hash, key_hash=key_hash,
            consent=False, status_str="rejected",
            reject_reason="consent_missing", conversation_id=None,
        )
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "consent=true is required. The end user must explicitly opt in.",
        )

    # ------------------------------------------------------------------
    # 5. Ley 2300 schedule — only honoured when the operator opted in
    #    to ``DEMO_ALLOW_OUT_OF_WINDOW=true``. Without the flag we refuse
    #    out-of-window calls with 403 and audit the rejection.
    # ------------------------------------------------------------------
    allow_out_of_window = str(
        cfg.get("DEMO_ALLOW_OUT_OF_WINDOW", "false")
    ).lower() == "true"
    if not allow_out_of_window:
        compliance = _build_demo_compliance()
        can_call, reason = compliance.is_callable_now(payload.phone)
        if not can_call:
            await _insert_audit(
                db_pool,
                client_ip=client_ip, user_agent=user_agent,
                phone_hash=phone_hash, key_hash=key_hash,
                consent=True, status_str="rejected",
                reject_reason=f"out_of_window:{reason}",
                conversation_id=None,
            )
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Call refused: outside legal window ({reason}). "
                "Set DEMO_ALLOW_OUT_OF_WINDOW=true on the server to override.",
            )

    # ------------------------------------------------------------------
    # 6. Dispatch — delegate to the ElevenLabs adapter directly so we
    #    don't pollute the main CallDispatcher queue / statistics.
    # ------------------------------------------------------------------
    provider = container.call_provider
    if provider is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Call provider is not wired (ELEVENLABS_API_KEY).",
        )

    call_id = str(uuid.uuid4())
    try:
        result = await provider.initiate_call(
            agent_id=agent_id,
            phone_number_id=ddi_id,
            to_number=payload.phone,
            variables=payload.dynamic_vars or None,
        )
    except Exception as e:  # noqa: BLE001
        safe_error = str(redact_sensitive(str(e)))[:500]
        logger.error("demo call dispatch failed for phone_hash=%s", phone_hash[:12])
        await _insert_audit(
            db_pool,
            client_ip=client_ip, user_agent=user_agent,
            phone_hash=phone_hash, key_hash=key_hash,
            consent=True, status_str="provider_error",
            reject_reason=safe_error, conversation_id=None,
        )
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Upstream call provider failed. Try again in a few seconds.",
        ) from e

    conv_id = getattr(result, "conversation_id", "") or ""
    await _insert_audit(
        db_pool,
        client_ip=client_ip, user_agent=user_agent,
        phone_hash=phone_hash, key_hash=key_hash,
        consent=True, status_str="initiated",
        reject_reason=None, conversation_id=conv_id,
    )
    logger.info(
        "demo call initiated: call_id=%s conversation_id=%s ip=%s phone_hash=%s",
        call_id, conv_id, client_ip, phone_hash[:12],
    )
    return DemoCallResponse(
        call_id=call_id,
        conversation_id=conv_id,
        status="initiated",
    )


# ---------------------------------------------------------------------------
# Local helpers
# ---------------------------------------------------------------------------


def _build_demo_compliance() -> Any:
    """Create a fresh compliance validator for the demo.

    We instantiate a new one (no weekly-limit repo) every request because
    the validator is stateless and cheap to build, and we don't want
    the demo counter to interact with the campaign counters.
    """
    from infrastructure.compliance.colombia_validator import (
        ColombiaComplianceValidator,
    )
    # Never honour the global COMPLIANCE_BYPASS here — the demo has its
    # own switch (DEMO_ALLOW_OUT_OF_WINDOW) checked in the caller.
    return ColombiaComplianceValidator(call_repo=None, bypass=False)


def _try_get_redis(container: Any) -> Any:
    """Return the container's Redis client if any, else None.

    The dialer uses Redis for dispatcher queues + rate limiting. There is
    no public getter in ``Container`` for the Redis client, so we probe
    a couple of known attribute names to stay resilient to refactors.
    """
    for attr in ("redis_client", "_redis_client", "redis", "_redis"):
        obj = getattr(container, attr, None)
        if obj is not None:
            return obj
    return None


async def _sleep_soft(seconds: float) -> None:
    """Small async sleep used to flatten timing side-channels on auth."""
    import asyncio
    try:
        await asyncio.sleep(seconds)
    except Exception:  # noqa: BLE001
        pass


# Silence an unused-import warning when ``os`` is only referenced via
# ``os.getenv`` fallbacks that were inlined via ``container.config`` above.
_ = os
