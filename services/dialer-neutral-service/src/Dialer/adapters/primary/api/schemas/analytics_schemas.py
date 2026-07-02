"""Pydantic schemas for analytics endpoints (/api/analytics/*).

Analytics are read-only aggregations over the ``calls`` table and its
``amd_*`` fields (stored inside ``outcome_data`` JSONB). For heavy queries
we rely on the ``campaign_stats`` materialized view maintained by Postgres.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CampaignAnalytics(BaseModel):
    """Aggregated row of the ``campaign_stats`` materialized view."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "campaign_id": "c_5f2e1a",
            "name": "Outbound April 2026",
            "status": "active",
            "total_calls": 42531,
            "answered": 15022,
            "voicemail": 11024,
            "no_answer": 14023,
            "failed": 2462,
            "contact_rate_pct": 35.3,
            "avg_duration_sec": 38.2,
            "last_call_at": "2026-04-22T19:52:12Z",
        }
    })

    campaign_id: str
    name: str
    status: str
    total_calls: int = 0
    answered: int = 0
    voicemail: int = 0
    no_answer: int = 0
    failed: int = 0
    contact_rate_pct: float = 0.0
    avg_duration_sec: float = 0.0
    last_call_at: Optional[datetime] = None


class AMDBreakdown(BaseModel):
    """Aggregate counts of AMD labels over a time window."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "window_start": "2026-04-21T00:00:00Z",
            "window_end": "2026-04-22T00:00:00Z",
            "total_classified": 128421,
            "human": 42512,
            "machine": 31220,
            "voicemail": 28441,
            "ivr": 9832,
            "silence_tone": 16416,
            "fallback_rate": 0.012,
            "avg_latency_ms": 52.7,
        }
    })

    window_start: datetime
    window_end: datetime
    total_classified: int
    human: int
    machine: int
    voicemail: int
    ivr: int
    silence_tone: int
    fallback_rate: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description=(
            "Share of classifications that ended up as Human fallback due to "
            "AMD backend failure. High values (>5%) indicate an AMD outage."
        ),
    )
    avg_latency_ms: float


class HourlyBucket(BaseModel):
    """One hourly row of the last-24h call throughput chart."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "hour": "2026-04-22T15:00:00Z",
            "total": 4210,
            "answered": 1502,
            "voicemail": 1104,
            "no_answer": 1402,
            "failed": 202,
            "contact_rate": 0.357,
        }
    })

    hour: datetime
    total: int
    answered: int
    voicemail: int
    no_answer: int
    failed: int
    contact_rate: float
