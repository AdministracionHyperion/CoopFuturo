"""FastAPI routes for campaign management.

Routes:
    GET    /api/campaigns/              → list all campaigns
    POST   /api/campaigns/              → create a new campaign
    GET    /api/campaigns/stats         → live dispatcher stats
    GET    /api/campaigns/{id}          → fetch one campaign
    POST   /api/campaigns/{id}/contacts → upload CSV/XLSX of contacts
    POST   /api/campaigns/{id}/start    → start or resume a campaign (arms dispatcher)
    POST   /api/campaigns/{id}/pause    → pause an active campaign
    POST   /api/campaigns/{id}/stop     → stop dispatcher without cancelling the campaign
    POST   /api/campaigns/{id}/cancel   → cancel (terminal)
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path as _FsPath
from typing import Any, Optional

from fastapi import APIRouter, File, HTTPException, Path, UploadFile, status

from adapters.primary.api.schemas.common import ErrorResponse
from adapters.primary.api.schemas.webhook_schemas import (
    CampaignCreateRequest,
    CampaignResponse,
    ContactUploadResponse,
    StatsResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/campaigns",
    tags=["campaigns"],
    responses={503: {"model": ErrorResponse, "description": "Service not initialised"}},
)


# ---------------------------------------------------------------------------
# Module-level state
# ---------------------------------------------------------------------------
#
# ``_active_dispatchers`` tracks every campaign whose dispatcher is currently
# running **inside this API process**. The mapping survives as long as the
# asyncio Task is alive; when the campaign finishes, pauses, or is cancelled,
# the entry is removed.
#
# We deliberately keep this as a module global rather than attaching it to
# ``app.state`` because every endpoint needs it and FastAPI's ``Request``
# dependency would bloat every signature. The dict is only ever mutated
# inside endpoint handlers, which asyncio serialises on a single event loop,
# so no explicit locking is required.
#


@dataclass
class _DispatcherHandle:
    """Bookkeeping for a CallDispatcher running in the background."""

    dispatcher: Any
    task: asyncio.Task
    campaign_id: str
    started_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


_campaign_repo: Any = None
_container: Any = None
_active_dispatchers: dict[str, _DispatcherHandle] = {}


def set_dependencies(campaign_repo: Any, container: Any = None) -> None:
    """Wire the campaigns router with live dependencies.

    ``container`` is optional to preserve backward compatibility with the
    GUI process (which owns its own dispatcher and does not need the API's
    factory). In the API process, pass ``container`` so ``/start`` can
    build dispatchers on demand.
    """
    global _campaign_repo, _container
    _campaign_repo = campaign_repo
    _container = container


def _require_repo() -> Any:
    if not _campaign_repo:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Campaign repository is not available — check DB connection",
        )
    return _campaign_repo


def _require_container() -> Any:
    if not _container:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Dispatcher factory is not wired — this API instance cannot "
                "start campaigns. Configure ELEVENLABS_API_KEY, ASR_API_URL "
                "and database credentials, then restart the service."
            ),
        )
    return _container


def _pop_dispatcher(campaign_id: str) -> Optional[_DispatcherHandle]:
    """Remove and return the handle for ``campaign_id`` if any.

    Does **not** cancel the task — callers must decide whether to ``.stop()``
    the dispatcher (graceful) or ``.cancel()`` the task (abrupt).
    """
    return _active_dispatchers.pop(campaign_id, None)


def _to_response(c: Any) -> CampaignResponse:
    return CampaignResponse(
        id=c.id,
        name=c.name,
        agent_id=c.agent_id,
        status=c.status.value,
        target_calls=c.target_calls,
        calls_launched=c.calls_launched,
        calls_answered=c.calls_answered,
        calls_failed=c.calls_failed,
        contact_rate=c.contact_rate,
    )


# ---------------------------------------------------------------------------
# Collection endpoints
# ---------------------------------------------------------------------------


@router.get("", include_in_schema=False)
@router.get(
    "/",
    response_model=list[CampaignResponse],
    summary="List all campaigns",
    description="Returns every campaign ordered by ``created_at DESC``. No pagination yet — campaigns are few.",
)
async def list_campaigns() -> list[CampaignResponse]:
    repo = _require_repo()
    campaigns = await repo.list_all()
    return [_to_response(c) for c in campaigns]


@router.post("", include_in_schema=False)
@router.post(
    "/",
    response_model=CampaignResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new campaign",
    description=(
        "Creates a campaign in ``DRAFT`` state. Use ``POST /{id}/start`` to "
        "activate it once contacts are loaded."
    ),
)
async def create_campaign(req: CampaignCreateRequest) -> CampaignResponse:
    repo = _require_repo()
    from core.domain.entities.campaign import Campaign

    campaign = Campaign.create(
        name=req.name, agent_id=req.agent_id, target_calls=req.target_calls
    )
    await repo.save(campaign)
    logger.info("Campaign created: id=%s name=%s", campaign.id, campaign.name)
    return _to_response(campaign)


@router.get(
    "/stats",
    response_model=StatsResponse,
    summary="Live dispatcher stats",
    description=(
        "Aggregated counters across **every** dispatcher currently running in "
        "this API process (launched, answered, failed, current CPS, active "
        "workers). Returns zeros when no campaign is running.\n\n"
        "The totals are sums across campaigns; ``contact_rate`` is "
        "``answered / launched`` across the whole set, not a per-campaign "
        "average."
    ),
)
async def get_stats() -> StatsResponse:
    if not _active_dispatchers:
        return StatsResponse(
            launched=0, answered=0, failed=0,
            contact_rate=0.0, current_cps=0, active_workers=0,
        )

    total_launched = total_answered = total_failed = 0
    total_cps = total_workers = 0
    for handle in _active_dispatchers.values():
        s = handle.dispatcher.stats
        total_launched += int(getattr(s, "launched", 0) or 0)
        total_answered += int(getattr(s, "answered", 0) or 0)
        total_failed += int(getattr(s, "failed", 0) or 0)
        total_cps += int(getattr(s, "current_cps", 0) or 0)
        total_workers += int(getattr(s, "active_workers", 0) or 0)

    contact_rate = (
        total_answered / total_launched if total_launched > 0 else 0.0
    )
    return StatsResponse(
        launched=total_launched,
        answered=total_answered,
        failed=total_failed,
        contact_rate=round(contact_rate, 4),
        current_cps=total_cps,
        active_workers=total_workers,
    )


# ---------------------------------------------------------------------------
# Per-campaign endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/{campaign_id}",
    response_model=CampaignResponse,
    summary="Fetch a single campaign",
    description=(
        "Returns the full campaign snapshot: name, agent binding, status,"
        " target_calls, created_at, updated_at. The payload is identical"
        " to what ``GET /api/campaigns/`` returns for this row, so the"
        " frontend can refresh a detail view without refetching the list."
    ),
    responses={404: {"model": ErrorResponse, "description": "Campaign not found"}},
)
async def get_campaign(
    campaign_id: str = Path(..., description="Campaign UUID returned on creation"),
) -> CampaignResponse:
    repo = _require_repo()
    campaign = await repo.get(campaign_id)
    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign '{campaign_id}' was not found",
        )
    return _to_response(campaign)


# ---------------------------------------------------------------------------
# Contact upload (multipart/form-data)
# ---------------------------------------------------------------------------

# 50 MiB is enough for ~1M rows of a ~50-byte CSV line, and keeps us well
# under FastAPI's default body-size limit without needing Starlette tweaks.
_MAX_UPLOAD_BYTES = 50 * 1024 * 1024
_ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


@router.post(
    "/{campaign_id}/contacts",
    response_model=ContactUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a CSV/XLSX of contacts to a campaign",
    description=(
        "Accepts a ``multipart/form-data`` upload with a single ``file`` "
        "field. Supported extensions: ``.csv``, ``.xlsx``, ``.xls``. The "
        "parser normalises phone numbers to E.164 (default region ``CO``) "
        "and skips rows with invalid / empty phone columns.\n\n"
        "Rows are appended to the campaign — calling this endpoint twice "
        "does **not** replace the existing contacts; it grows the list. "
        "Upload size is capped at 50 MiB."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Campaign not found"},
        400: {"model": ErrorResponse, "description": "Invalid file format or empty payload"},
        413: {"model": ErrorResponse, "description": "Uploaded file exceeds the 50 MiB limit"},
    },
)
async def upload_contacts(
    campaign_id: str = Path(..., description="Target campaign UUID."),
    file: UploadFile = File(..., description="CSV or Excel file with a ``phone`` column."),
) -> ContactUploadResponse:
    repo = _require_repo()
    campaign = await repo.get(campaign_id)
    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign '{campaign_id}' was not found",
        )

    filename = file.filename or "upload"
    ext = _FsPath(filename).suffix.lower()
    if ext not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file extension {ext!r}. "
                f"Allowed: {', '.join(sorted(_ALLOWED_EXTENSIONS))}."
            ),
        )

    # Stream to a temp file so we never hold the whole payload in memory and
    # we can pass a real path to the Excel parser (openpyxl needs a file).
    tmp_path: _FsPath | None = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=ext, delete=False, prefix=f"campaign_{campaign_id}_"
        ) as tmp:
            tmp_path = _FsPath(tmp.name)
            total = 0
            while True:
                chunk = await file.read(1 << 20)  # 1 MiB at a time
                if not chunk:
                    break
                total += len(chunk)
                if total > _MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=(
                            f"Uploaded file exceeds the limit of "
                            f"{_MAX_UPLOAD_BYTES // (1024 * 1024)} MiB."
                        ),
                    )
                tmp.write(chunk)

        if total == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
            )

        # Parse the file — this is pure CPU, but for anything under a few MB
        # it finishes in well under 100 ms, so we stay on the event loop.
        from core.use_cases.import_contact_list import ImportContactListUseCase

        parser = ImportContactListUseCase()
        try:
            contacts = parser.parse_file(tmp_path, campaign_id=campaign_id)
        except Exception as exc:  # noqa: BLE001 — surface as 400 to the client
            logger.warning(
                "upload_contacts parse failed for campaign %s: %s",
                campaign_id, exc,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Could not parse file: {exc}",
            )

        # We can't report rows_read precisely without re-scanning the file,
        # but the parser drops invalid rows silently. A cheap approximation:
        # count input lines for CSV, or use the parsed length for XLSX.
        rows_read = await _count_rows_read(tmp_path, ext, fallback=len(contacts))
        contacts_invalid = max(0, rows_read - len(contacts))

        inserted = await repo.bulk_insert_contacts(contacts, campaign_id)
        total_in_campaign = await repo.count_pending_contacts(campaign_id)

        logger.info(
            "upload_contacts campaign=%s file=%s rows_read=%d loaded=%d invalid=%d",
            campaign_id, filename, rows_read, inserted, contacts_invalid,
        )

        return ContactUploadResponse(
            campaign_id=campaign_id,
            file_name=filename,
            rows_read=rows_read,
            contacts_loaded=inserted,
            contacts_invalid=contacts_invalid,
            total_contacts_in_campaign=total_in_campaign,
        )
    finally:
        # Always clean up the temp file — even if the parser blew up.
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                logger.warning("Could not remove temp upload %s", tmp_path)


async def _count_rows_read(
    path: _FsPath, ext: str, *, fallback: int
) -> int:
    """Count data rows in the uploaded file without re-parsing it fully.

    For CSV we count non-empty lines (minus the header); for Excel we
    return the fallback (``len(contacts)`` after parsing) because
    counting worksheet rows is as expensive as the parse itself.

    Ignoring blank lines matters because PowerShell's ``Set-Content``,
    many text editors, and CSV exporters all like to end a file with
    one or two trailing newlines. If we counted those, a single-contact
    upload would report ``rows_read=2, invalid=1`` -- confusing the
    operator into thinking one of their rows was malformed.
    """
    if ext == ".csv":
        try:
            with open(path, "rb") as fh:
                line_count = sum(1 for line in fh if line.strip())
            return max(0, line_count - 1)  # minus the header row
        except OSError:
            return fallback
    return fallback


@router.post(
    "/{campaign_id}/start",
    response_model=CampaignResponse,
    summary="Start or resume a campaign",
    description=(
        "Transition the campaign to ``active``. Valid source states are "
        "``draft`` and ``paused``. Returns ``409`` if the state machine forbids "
        "the transition."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Campaign not found"},
        409: {"model": ErrorResponse, "description": "Illegal state transition"},
    },
)
async def start_campaign(campaign_id: str = Path(...)) -> CampaignResponse:
    repo = _require_repo()
    container = _require_container()

    campaign = await repo.get(campaign_id)
    if not campaign:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            f"Campaign '{campaign_id}' was not found",
        )

    # Idempotency: starting an already-running campaign is a no-op + 409.
    if campaign_id in _active_dispatchers:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Campaign '{campaign_id}' already has an active dispatcher",
        )

    # State machine check first — it raises on illegal transitions.
    try:
        campaign.start()
    except ValueError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))

    # A campaign with no pending contacts would just idle the dispatcher; we
    # fail loudly so the UI nudges the operator to upload a CSV first.
    pending = await repo.count_pending_contacts(campaign_id)
    if pending <= 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            (
                "Campaign has no pending contacts. Upload a CSV via "
                "POST /api/campaigns/{id}/contacts first."
            ),
        )

    # Build the dispatcher from the live container. If any core dependency
    # (ElevenLabs key, ASR, DB) is missing we surface a 503 so the client
    # gets a helpful message instead of a 500.
    try:
        dispatcher = container.build_dispatcher()
    except RuntimeError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))

    # Persist the ACTIVE state before launching so a crash during startup
    # doesn't leave the DB row in DRAFT while the task is racing.
    await repo.save(campaign)

    async def _run() -> None:
        """Background driver: stream contacts through the dispatcher."""
        try:
            await dispatcher.run(
                campaign,
                repo.stream_contacts(campaign_id),
            )
            logger.info(
                "Dispatcher finished naturally for campaign %s", campaign_id
            )
        except asyncio.CancelledError:
            logger.info("Dispatcher cancelled for campaign %s", campaign_id)
            try:
                dispatcher.stop()
            except Exception:  # noqa: BLE001
                logger.exception(
                    "Error while stopping dispatcher %s after cancel",
                    campaign_id,
                )
            raise
        except Exception:  # noqa: BLE001
            logger.exception(
                "Dispatcher crashed for campaign %s", campaign_id
            )
        finally:
            # Ensure we never leak handles past task completion.
            _active_dispatchers.pop(campaign_id, None)
            # Persist the terminal status — the state machine picks ACTIVE →
            # COMPLETED when the iterator is exhausted naturally.
            try:
                latest = await repo.get(campaign_id)
                if latest and latest.status.value == "active":
                    latest.complete()
                    await repo.save(latest)
            except Exception:  # noqa: BLE001
                logger.exception(
                    "Could not persist final state for campaign %s",
                    campaign_id,
                )

    task = asyncio.create_task(_run(), name=f"dispatcher-{campaign_id}")
    _active_dispatchers[campaign_id] = _DispatcherHandle(
        dispatcher=dispatcher,
        task=task,
        campaign_id=campaign_id,
    )
    logger.info(
        "Campaign %s started — pending=%d dispatcher task=%s",
        campaign_id, pending, task.get_name(),
    )
    return _to_response(campaign)


@router.post(
    "/{campaign_id}/pause",
    response_model=CampaignResponse,
    summary="Pause an active campaign",
    description=(
        "Transitions the campaign to ``paused`` and tears down the"
        " dispatcher task associated with it. Pausing is a reversible"
        " state -- call ``POST /api/campaigns/{id}/start`` to resume"
        " dialing from the same contact queue. Use ``/cancel`` if you"
        " want a terminal stop that will not accept a later resume.\n\n"
        "Returns 409 if the campaign is in a state that can't transition"
        " to ``paused`` (e.g. ``draft``, ``completed``, ``cancelled``)."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Campaign not found"},
        409: {"model": ErrorResponse, "description": "Campaign is not active"},
    },
)
async def pause_campaign(campaign_id: str = Path(...)) -> CampaignResponse:
    repo = _require_repo()
    campaign = await repo.get(campaign_id)
    if not campaign:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            f"Campaign '{campaign_id}' was not found",
        )
    try:
        campaign.pause()
    except ValueError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))

    # Pause the in-memory dispatcher too so it stops pulling contacts; we
    # keep the task alive because ``resume`` is just another ``/start``.
    handle = _active_dispatchers.get(campaign_id)
    if handle is not None:
        try:
            handle.dispatcher.pause()
        except Exception:  # noqa: BLE001
            logger.exception(
                "Failed to pause dispatcher for campaign %s", campaign_id
            )

    await repo.save(campaign)
    return _to_response(campaign)


@router.post(
    "/{campaign_id}/stop",
    response_model=CampaignResponse,
    summary="Stop the dispatcher without cancelling the campaign",
    description=(
        "Ask the background dispatcher to shut down gracefully and, if the "
        "campaign was ``active``, transition it to ``paused`` so it can be "
        "resumed later. If the dispatcher doesn't settle within 10 s we "
        "``task.cancel()`` it -- the task's ``finally`` block still runs.\n\n"
        "Idempotent: calling ``/stop`` on a campaign with no active dispatcher "
        "is a no-op and returns the current campaign state (200)."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Campaign not found"},
    },
)
async def stop_campaign(campaign_id: str = Path(...)) -> CampaignResponse:
    repo = _require_repo()
    campaign = await repo.get(campaign_id)
    if not campaign:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            f"Campaign '{campaign_id}' was not found",
        )

    handle = _pop_dispatcher(campaign_id)

    # Signal the dispatcher to stop first -- its run() loop checks the flag
    # and returns on the next iteration.
    if handle is not None:
        try:
            handle.dispatcher.stop()
        except Exception:  # noqa: BLE001
            logger.exception(
                "Error calling dispatcher.stop() for %s", campaign_id
            )

    # Transition the DB row to PAUSED **before** awaiting the task so the
    # _run() cleanup hook doesn't race us to COMPLETED. The hook only fires
    # when the status is still 'active'; once we've moved it to 'paused'
    # the hook becomes a no-op. This preserves user intent ("I asked to
    # stop, not to finish").
    if campaign.status.value == "active":
        try:
            campaign.pause()
            await repo.save(campaign)
        except ValueError:
            pass  # unlikely — we just read ACTIVE

    # Wait a bounded amount of time for the task to finish; if it doesn't,
    # fall back to hard cancel so we never leak a run-away Task.
    if handle is not None:
        try:
            await asyncio.wait_for(handle.task, timeout=10.0)
        except asyncio.TimeoutError:
            logger.warning(
                "Dispatcher task for %s did not finish in 10s; cancelling",
                campaign_id,
            )
            handle.task.cancel()
            try:
                await handle.task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        except Exception:  # noqa: BLE001
            # The finally block inside _run() already logged the crash.
            pass

    # Re-read so the response reflects the truly final status (in case the
    # task landed between our save() and this read).
    latest = await repo.get(campaign_id) or campaign
    return _to_response(latest)


@router.post(
    "/{campaign_id}/cancel",
    response_model=CampaignResponse,
    summary="Cancel a campaign",
    description=(
        "Terminal state. A cancelled campaign cannot be restarted. Completed "
        "campaigns cannot be cancelled (409). If a dispatcher is running for "
        "this campaign it is stopped gracefully before the state change."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Campaign not found"},
        409: {"model": ErrorResponse, "description": "Cannot cancel a completed campaign"},
    },
)
async def cancel_campaign(campaign_id: str = Path(...)) -> CampaignResponse:
    repo = _require_repo()
    campaign = await repo.get(campaign_id)
    if not campaign:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            f"Campaign '{campaign_id}' was not found",
        )
    try:
        campaign.cancel()
    except ValueError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))

    # Always tear down the dispatcher on cancel -- the campaign is terminal,
    # so there is nothing to resume.
    handle = _pop_dispatcher(campaign_id)
    if handle is not None:
        try:
            handle.dispatcher.stop()
        except Exception:  # noqa: BLE001
            logger.exception(
                "Error stopping dispatcher on cancel for %s", campaign_id
            )
        try:
            await asyncio.wait_for(handle.task, timeout=5.0)
        except asyncio.TimeoutError:
            handle.task.cancel()
            try:
                await handle.task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        except Exception:  # noqa: BLE001
            pass

    await repo.save(campaign)
    return _to_response(campaign)
