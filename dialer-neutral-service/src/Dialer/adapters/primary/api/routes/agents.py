"""FastAPI routes for ElevenLabs agents (/api/agents/*).

These endpoints proxy read-only calls to the ElevenLabs API. They are thin
wrappers around ``ElevenLabsAgentRepo``, kept here so the frontend can
populate the agent-selector dropdown without calling ElevenLabs directly
with a privileged API key.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Path, Query, status

from adapters.primary.api.schemas.agent_schemas import AgentResponse
from adapters.primary.api.schemas.common import ErrorResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/agents",
    tags=["agents"],
    responses={
        503: {"model": ErrorResponse, "description": "ElevenLabs not configured"},
    },
)

_agent_repo: Any = None
_phone_repo: Any = None


def set_dependencies(agent_repo: Any, phone_repo: Any = None) -> None:
    """Register the agent repo and, optionally, the phone-number repo.

    The phone repo is used to compute ``phone_count`` per agent: EL's
    ``/convai/agents`` endpoint returns a summary view that omits the
    ``phone_numbers`` array, so we need a second call to ``/convai/phone-numbers``
    and a group-by on ``assigned_agent.agent_id`` to produce the number
    the frontend's "Clon-AI (2 DDIs)" label expects.
    """
    global _agent_repo, _phone_repo
    _agent_repo = agent_repo
    _phone_repo = phone_repo


def _require_repo() -> Any:
    if not _agent_repo:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ElevenLabs agent repository is not available (missing API key?)",
        )
    return _agent_repo


async def _phone_counts_by_agent() -> dict[str, int]:
    """Return ``{agent_id: count}`` using the EL phone-numbers endpoint.

    Returns an empty dict (so all counts default to 0) when the repo is
    not wired or the upstream call fails -- we prefer a degraded but
    successful listing to a hard 500.
    """
    if _phone_repo is None:
        return {}
    try:
        numbers = await _phone_repo.list_phone_numbers()
    except Exception as exc:  # noqa: BLE001
        logger.warning("list_phone_numbers failed, phone_count will be 0: %s", exc)
        return {}

    counts: dict[str, int] = {}
    for pn in numbers:
        # EL nests the agent link under ``assigned_agent.agent_id``. Older
        # account generations used a flat ``assigned_agent_id``; we try
        # both so the frontend stays accurate across workspaces.
        assigned = pn.get("assigned_agent") or {}
        agent_id = (
            assigned.get("agent_id")
            if isinstance(assigned, dict)
            else None
        ) or pn.get("assigned_agent_id")
        if agent_id:
            counts[agent_id] = counts.get(agent_id, 0) + 1
    return counts


@router.get("", include_in_schema=False)
@router.get(
    "/",
    response_model=list[AgentResponse],
    summary="List ElevenLabs agents",
    description=(
        "Proxies ``GET /v1/convai/agents``. Results are cached in memory until "
        "``?refresh=true`` is passed. Cheap to call — ideal for populating the "
        "campaign-creation dropdown."
    ),
)
async def list_agents(
    refresh: bool = Query(
        False,
        description="Bypass the in-memory cache and re-fetch from ElevenLabs.",
    ),
) -> list[AgentResponse]:
    repo = _require_repo()
    try:
        agents = await repo.list_agents(force_refresh=refresh)
    except Exception as e:  # noqa: BLE001
        logger.exception("Failed to list agents")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"ElevenLabs upstream error: {e}",
        )

    # EL's ``/convai/agents`` summary response does NOT include the agent's
    # phone_numbers array -- ``Agent.phone_numbers`` is therefore always []
    # and computing ``phone_count`` from it gave 0 across the board,
    # which is what the UI was showing ("Clon-AI (0 DDIs)"). We rebuild
    # the count from ``/convai/phone-numbers`` which does carry the link
    # via ``assigned_agent.agent_id``.
    counts = await _phone_counts_by_agent()

    return [
        AgentResponse(
            agent_id=a.agent_id,
            name=a.name,
            created_at=a.created_at,
            tags=a.tags,
            phone_count=counts.get(a.agent_id, len(a.phone_numbers)),
        )
        for a in agents
    ]


@router.get(
    "/{agent_id}",
    summary="Fetch one agent's full configuration",
    description=(
        "Proxies ``GET /v1/convai/agents/{id}`` and returns the raw ElevenLabs "
        "response — useful for the prompt editor and voice preview panels."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Agent not found"},
        502: {"model": ErrorResponse, "description": "ElevenLabs upstream error"},
    },
)
async def get_agent(
    agent_id: str = Path(..., description="ElevenLabs agent identifier."),
) -> dict:
    repo = _require_repo()
    try:
        return await repo.get_agent(agent_id)
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        code = (
            status.HTTP_404_NOT_FOUND
            if "404" in msg
            else status.HTTP_502_BAD_GATEWAY
        )
        logger.warning("get_agent(%s) failed: %s", agent_id, msg)
        raise HTTPException(status_code=code, detail=msg)
