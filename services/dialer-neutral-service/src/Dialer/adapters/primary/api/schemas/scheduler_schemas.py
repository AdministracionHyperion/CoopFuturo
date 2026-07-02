"""Pydantic schemas for ML scheduler endpoints (/api/scheduler/*)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CPSSlot(BaseModel):
    """Target CPS for one hour of a weekday (Colombia operational window)."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "hour": 15,
            "weekday": 2,
            "base_cps": 60,
            "predicted_cps": 68,
            "effective_cps": 68,
            "calls_in_slot": 12450,
            "calls_answered": 5321,
            "slot_contact_rate": 0.4275,
        }
    })

    hour: int = Field(..., ge=0, le=23)
    weekday: Optional[int] = Field(None, ge=0, le=6, description="0=Mon, 6=Sun.")
    base_cps: int = Field(..., ge=0, description="Baseline CPS from the Colombia profile.")
    predicted_cps: Optional[int] = Field(
        None, ge=0, description="CPS predicted by the ML model for this slot."
    )
    effective_cps: int = Field(..., ge=0, description="CPS actually used (predicted > base > override).")
    calls_in_slot: int = 0
    calls_answered: int = 0
    slot_contact_rate: float = Field(0.0, ge=0.0, le=1.0)


class SchedulerStateResponse(BaseModel):
    """Top-level scheduler state — live CPS, ML status, next retrain ETA."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "current_cps": 42,
            "mode": "ml",
            "ml_model_loaded": True,
            "ml_last_trained_at": "2026-04-22T12:00:00Z",
            "ml_samples_count": 45210,
            "baseline_profile": "colombia_v1",
            "timezone": "America/Bogota",
        }
    })

    current_cps: int
    mode: str = Field(..., description="'ml', 'manual' or 'baseline'.")
    ml_model_loaded: bool
    ml_last_trained_at: Optional[datetime] = None
    ml_samples_count: Optional[int] = None
    baseline_profile: str = "colombia_v1"
    timezone: str = "America/Bogota"


class CPSOverrideRequest(BaseModel):
    """Body for ``POST /api/scheduler/cps`` — override the CPS manually."""

    model_config = ConfigDict(json_schema_extra={
        "example": {"cps": 25}
    })

    cps: int = Field(..., ge=0, le=200, description="Target CPS. ``0`` clears the override and returns to ML/baseline.")


class RetrainResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "status": "ok",
            "trained": True,
            "samples_used": 45210,
            "trained_at": "2026-04-22T20:10:00Z",
        }
    })

    status: str
    trained: bool
    samples_used: Optional[int] = None
    trained_at: Optional[datetime] = None
    message: Optional[str] = None
