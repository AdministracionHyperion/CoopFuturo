"""Project-neutral internal dialer contracts.

These routes are the recommended integration surface for new projects. They
reuse the hardened dry-run, idempotency and blocked-dispatch handlers from the
legacy internal Hyperion route while exposing a neutral path.
"""

from __future__ import annotations

from fastapi import APIRouter, Header, Request, status

from adapters.primary.api.routes.internal_hyperion import (
    close_internal_hyperion_idempotency_store as close_internal_dialer_idempotency_store,
    configure_internal_hyperion_idempotency_store as configure_internal_dialer_idempotency_store,
    hyperion_call_dispatch_blocked,
    hyperion_call_dry_run,
    hyperion_internal_readiness,
    reset_internal_hyperion_idempotency_for_tests as reset_internal_dialer_idempotency_for_tests,
    set_idempotency_store_for_tests,
)
from adapters.primary.api.schemas.hyperion_internal_schemas import (
    HyperionDispatchBlockedResponse,
    HyperionDryRunResponse,
    InternalEndpointReadinessResponse,
)


router = APIRouter(
    prefix="/internal/dialer",
    tags=["internal"],
)


@router.post(
    "/calls/dry-run",
    response_model=HyperionDryRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Validate a project-neutral internal single-call contract without dialing",
    description=(
        "Validates the future single-call payload and idempotency key. It never "
        "calls a provider, never dials a number and never performs provider egress."
    ),
)
async def dialer_call_dry_run(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> HyperionDryRunResponse:
    return await hyperion_call_dry_run(request, idempotency_key)


@router.post(
    "/calls/dispatch",
    response_model=HyperionDispatchBlockedResponse,
    status_code=status.HTTP_403_FORBIDDEN,
    summary="Blocked future project-neutral live dispatch contract",
    description=(
        "Future-only contract. Live dispatch is deliberately disabled in this "
        "neutral service baseline, so this endpoint never calls a provider."
    ),
)
async def dialer_call_dispatch_blocked(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> HyperionDispatchBlockedResponse:
    return await hyperion_call_dispatch_blocked(request, idempotency_key)


@router.get(
    "/readiness",
    response_model=InternalEndpointReadinessResponse,
    summary="Report project-neutral internal dialer readiness gates",
    description=(
        "Static readiness for neutral internal dialer endpoints. It does not "
        "ping Postgres, call ElevenLabs, dial a number or perform provider egress."
    ),
)
async def dialer_internal_readiness(
    request: Request,
) -> InternalEndpointReadinessResponse:
    return await hyperion_internal_readiness(request)
