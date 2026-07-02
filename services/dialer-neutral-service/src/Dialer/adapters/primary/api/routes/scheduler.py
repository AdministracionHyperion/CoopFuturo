"""FastAPI routes for the ML scheduler (/api/scheduler/*).

Exposes the CPS decisions the dispatcher uses when launching calls. The
scheduler is deterministic during the first hours (Colombia baseline) and
switches to ML-predicted rates once enough data has been collected.

Routes:
    GET    /api/scheduler/              → current state
    GET    /api/scheduler/schedule      → weekly CPS grid (weekday × hour)
    POST   /api/scheduler/cps           → manual override
    POST   /api/scheduler/retrain       → force a retrain cycle
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, status

from adapters.primary.api.schemas.common import ErrorResponse
from adapters.primary.api.schemas.scheduler_schemas import (
    CPSOverrideRequest,
    CPSSlot,
    RetrainResponse,
    SchedulerStateResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/scheduler",
    tags=["scheduler"],
    responses={
        503: {"model": ErrorResponse, "description": "Scheduler not available"},
    },
)

_scheduler: Any = None


def set_dependencies(scheduler: Any) -> None:
    global _scheduler
    _scheduler = scheduler


def _require_scheduler() -> Any:
    if not _scheduler:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML scheduler is not initialised (requires DB + model path).",
        )
    return _scheduler


def _model_mtime(scheduler: Any) -> datetime | None:
    path = getattr(scheduler, "_model_path", None)
    if not path:
        return None
    try:
        stat = path.stat()
        return datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
    except (OSError, AttributeError):
        return None


@router.get("", include_in_schema=False)
@router.get(
    "/",
    response_model=SchedulerStateResponse,
    summary="Current scheduler state",
    description=(
        "Returns the live CPS, operating mode, and ML-model metadata. "
        "``mode=baseline`` when the ML model is not trained yet; "
        "``mode=manual`` when a CPS override is active; ``mode=ml`` otherwise."
    ),
)
async def get_state() -> SchedulerStateResponse:
    scheduler = _require_scheduler()
    override = getattr(scheduler, "_cps_override", None)
    is_trained = bool(getattr(scheduler, "_is_trained", False))

    if override is not None:
        mode = "manual"
    elif is_trained:
        mode = "ml"
    else:
        mode = "baseline"

    return SchedulerStateResponse(
        current_cps=int(scheduler.get_current_cps()),
        mode=mode,
        ml_model_loaded=is_trained,
        ml_last_trained_at=_model_mtime(scheduler),
        ml_samples_count=None,  # would require DB count — skipped for now
        baseline_profile="colombia_v1",
        timezone="America/Bogota",
    )


@router.get(
    "/schedule",
    response_model=list[CPSSlot],
    summary="Weekly CPS schedule grid",
    description=(
        "Returns every (weekday, hour) slot with its baseline CPS and "
        "contact-rate. Useful for rendering a heat-map of the operational "
        "window. Sunday is always empty (Ley 2300 forbids outbound calls)."
    ),
)
async def get_schedule() -> list[CPSSlot]:
    scheduler = _require_scheduler()
    from infrastructure.ml.scheduler_model import (
        COLOMBIA_CONTACT_RATE,
        COLOMBIA_CPS_SCHEDULE,
    )

    slots: list[CPSSlot] = []
    for (hour, weekday), base_cps in sorted(COLOMBIA_CPS_SCHEDULE.items()):
        rate = COLOMBIA_CONTACT_RATE.get((hour, weekday), 0.0)
        slots.append(
            CPSSlot(
                hour=hour,
                weekday=weekday,
                base_cps=base_cps,
                predicted_cps=None,
                effective_cps=base_cps,
                calls_in_slot=0,
                calls_answered=0,
                slot_contact_rate=rate,
            )
        )
    return slots


@router.post(
    "/cps",
    response_model=SchedulerStateResponse,
    summary="Override CPS manually",
    description=(
        "Set a fixed CPS that bypasses the ML/baseline decision. Send "
        "``cps=0`` to clear the override and return to the automatic mode."
    ),
)
async def override_cps(req: CPSOverrideRequest) -> SchedulerStateResponse:
    scheduler = _require_scheduler()
    scheduler.set_cps_override(req.cps if req.cps > 0 else None)
    logger.info("CPS override set to %s", req.cps if req.cps > 0 else "AUTO")
    return await get_state()


@router.post(
    "/retrain",
    response_model=RetrainResponse,
    summary="Force a retrain cycle",
    description=(
        "Runs the retrain job synchronously using the last 24h of call "
        "outcomes from the DB. Returns ``trained=false`` when there are "
        "fewer than 1000 samples (minimum required by the model)."
    ),
)
async def retrain() -> RetrainResponse:
    scheduler = _require_scheduler()
    try:
        await scheduler.retrain()
    except Exception as e:  # noqa: BLE001
        logger.exception("Retrain failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Retrain crashed: {e}",
        )
    return RetrainResponse(
        status="ok",
        trained=bool(getattr(scheduler, "_is_trained", False)),
        trained_at=_model_mtime(scheduler),
    )
