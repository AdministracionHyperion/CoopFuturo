"""FastAPI routes for analytics dashboards (/api/analytics/*).

These endpoints are read-only aggregations over the ``calls`` table. They
go directly against the DB pool (not a repository port) because the
queries are inherently SQL-shaped.

Routes:
    GET  /api/analytics/campaigns            → per-campaign stats
    GET  /api/analytics/amd-breakdown        → AMD label histogram
    GET  /api/analytics/hourly               → last-24h throughput chart
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query, status

from adapters.primary.api.schemas.analytics_schemas import (
    AMDBreakdown,
    CampaignAnalytics,
    HourlyBucket,
)
from adapters.primary.api.schemas.common import ErrorResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/analytics",
    tags=["analytics"],
    responses={
        503: {"model": ErrorResponse, "description": "Database not available"},
    },
)

_db_pool: Any = None


def set_dependencies(db_pool: Any) -> None:
    global _db_pool
    _db_pool = db_pool


def _require_pool() -> Any:
    if not _db_pool:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database pool is not available.",
        )
    return _db_pool


# ---------------------------------------------------------------------------
# Per-campaign analytics
# ---------------------------------------------------------------------------


@router.get(
    "/campaigns",
    response_model=list[CampaignAnalytics],
    summary="Per-campaign aggregated stats",
    description=(
        "Reads from ``campaign_stats`` if available, otherwise falls back to "
        "an on-the-fly aggregation over the ``calls`` table. Designed for the "
        "campaigns overview page."
    ),
)
async def campaign_stats() -> list[CampaignAnalytics]:
    pool = _require_pool()
    async with pool.acquire() as conn:
        try:
            rows = await conn.fetch(
                """SELECT campaign_id, name, status,
                          total_calls, answered, voicemail, no_answer, failed,
                          contact_rate_pct, avg_duration_sec, last_call_at
                     FROM campaign_stats
                     ORDER BY last_call_at DESC NULLS LAST"""
            )
        except Exception:
            # Materialised view missing → fall back to live aggregation.
            logger.debug(
                "campaign_stats materialised view unavailable — using live query"
            )
            rows = await conn.fetch(
                """SELECT
                        c.id AS campaign_id,
                        c.name,
                        c.status,
                        COUNT(ca.id) AS total_calls,
                        COUNT(*) FILTER (WHERE ca.status = 'answered')   AS answered,
                        COUNT(*) FILTER (WHERE ca.status = 'voicemail')  AS voicemail,
                        COUNT(*) FILTER (WHERE ca.status = 'no_answer')  AS no_answer,
                        COUNT(*) FILTER (WHERE ca.status = 'failed')     AS failed,
                        CASE WHEN COUNT(ca.id) > 0
                             THEN 100.0 * COUNT(*) FILTER (WHERE ca.status = 'answered')::float / COUNT(ca.id)
                             ELSE 0.0 END AS contact_rate_pct,
                        COALESCE(AVG(ca.duration_sec), 0) AS avg_duration_sec,
                        MAX(ca.initiated_at) AS last_call_at
                    FROM campaigns c
                    LEFT JOIN calls ca ON ca.campaign_id = c.id
                    GROUP BY c.id, c.name, c.status
                    ORDER BY last_call_at DESC NULLS LAST"""
            )

    # asyncpg returns campaign_id as a UUID object; Pydantic expects a str.
    # Coerce UUID/None fields before validation so the response never 500s.
    result: list[CampaignAnalytics] = []
    for r in rows:
        data = dict(r)
        if data.get("campaign_id") is not None:
            data["campaign_id"] = str(data["campaign_id"])
        # Numeric aggregates may come back as Decimal — coerce to float
        # for clean JSON serialisation.
        for key in ("contact_rate_pct", "avg_duration_sec"):
            if data.get(key) is not None:
                data[key] = float(data[key])
        result.append(CampaignAnalytics(**data))
    return result


# ---------------------------------------------------------------------------
# AMD breakdown
# ---------------------------------------------------------------------------


@router.get(
    "/amd-breakdown",
    response_model=AMDBreakdown,
    summary="AMD label distribution over a time window",
    description=(
        "Aggregates the AMD label attached to every call in the requested "
        "window. The ``fallback_rate`` shows the share of classifications "
        "that were made with the AMD backend unreachable — a sudden spike "
        "indicates an AMD outage."
    ),
)
async def amd_breakdown(
    hours: int = Query(
        24, ge=1, le=168, description="Window size in hours (max 7 days)."
    ),
) -> AMDBreakdown:
    pool = _require_pool()
    window_end = datetime.now(timezone.utc)
    window_start = window_end - timedelta(hours=hours)

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """SELECT
                    COUNT(*) FILTER (WHERE outcome_data ? 'amd')                            AS total_classified,
                    COUNT(*) FILTER (WHERE (outcome_data->'amd'->>'label')::int = 0)        AS human,
                    COUNT(*) FILTER (WHERE (outcome_data->'amd'->>'label')::int = 1)        AS machine,
                    COUNT(*) FILTER (WHERE (outcome_data->'amd'->>'label')::int = 2)        AS voicemail,
                    COUNT(*) FILTER (WHERE (outcome_data->'amd'->>'label')::int = 3)        AS ivr,
                    COUNT(*) FILTER (WHERE (outcome_data->'amd'->>'label')::int = 4)        AS silence_tone,
                    COUNT(*) FILTER (WHERE (outcome_data->'amd'->>'was_fallback')::bool)    AS fallbacks,
                    AVG((outcome_data->'amd'->>'latency_ms')::float)                        AS avg_latency_ms
                FROM calls
                WHERE initiated_at BETWEEN $1 AND $2
                  AND outcome_data ? 'amd'""",
            window_start, window_end,
        )

    total = int(row["total_classified"] or 0)
    fallbacks = int(row["fallbacks"] or 0)
    return AMDBreakdown(
        window_start=window_start,
        window_end=window_end,
        total_classified=total,
        human=int(row["human"] or 0),
        machine=int(row["machine"] or 0),
        voicemail=int(row["voicemail"] or 0),
        ivr=int(row["ivr"] or 0),
        silence_tone=int(row["silence_tone"] or 0),
        fallback_rate=(fallbacks / total) if total else 0.0,
        avg_latency_ms=float(row["avg_latency_ms"] or 0.0),
    )


# ---------------------------------------------------------------------------
# Hourly throughput
# ---------------------------------------------------------------------------


@router.get(
    "/hourly",
    response_model=list[HourlyBucket],
    summary="Hourly call throughput for the last N hours",
    description="One row per hour bucket in UTC, newest first.",
)
async def hourly(
    hours: int = Query(
        24, ge=1, le=168, description="Window size in hours (max 7 days)."
    ),
    campaign_id: Optional[str] = Query(
        None, description="Optional — restrict to one campaign."
    ),
) -> list[HourlyBucket]:
    pool = _require_pool()
    params: list[Any] = [datetime.now(timezone.utc) - timedelta(hours=hours)]
    campaign_filter = ""
    if campaign_id:
        params.append(campaign_id)
        campaign_filter = "AND campaign_id = $2"

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            f"""SELECT
                    date_trunc('hour', initiated_at) AS hour,
                    COUNT(*)                                                  AS total,
                    COUNT(*) FILTER (WHERE status = 'answered')               AS answered,
                    COUNT(*) FILTER (WHERE status = 'voicemail')              AS voicemail,
                    COUNT(*) FILTER (WHERE status = 'no_answer')              AS no_answer,
                    COUNT(*) FILTER (WHERE status = 'failed')                 AS failed
                FROM calls
                WHERE initiated_at >= $1 {campaign_filter}
                GROUP BY 1
                ORDER BY 1 DESC""",
            *params,
        )

    result: list[HourlyBucket] = []
    for r in rows:
        total = int(r["total"] or 0)
        answered = int(r["answered"] or 0)
        result.append(
            HourlyBucket(
                hour=r["hour"],
                total=total,
                answered=answered,
                voicemail=int(r["voicemail"] or 0),
                no_answer=int(r["no_answer"] or 0),
                failed=int(r["failed"] or 0),
                contact_rate=(answered / total) if total else 0.0,
            )
        )
    return result
