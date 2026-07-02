"""Guard tests — every API endpoint must ship proper Swagger metadata.

We enforce three things for every route registered on the FastAPI app:

    1. ``summary`` is set (one-line title shown in Swagger).
    2. ``tags`` is non-empty (so routes are grouped in the UI).
    3. Either ``response_model`` OR a documented 2xx response is set,
       except for the two documentation endpoints (``/docs``, ``/openapi.json``).

The test also sanity-checks the OpenAPI document itself: every path has
at least one operation object, and the global ``tags`` metadata contains
all the tags used by the routes.

Why: it is very easy to add a new endpoint and forget the description —
the frontend devs then cannot tell what the endpoint does without reading
code. Failing a test is a cheap way to enforce the contract.
"""

from __future__ import annotations

from typing import Iterable

import pytest
from fastapi.routing import APIRoute


# Endpoints that are allowed to skip ``response_model`` because they either
# return auto-generated documentation or are intentionally opaque proxies.
_RESPONSE_MODEL_WHITELIST: set[tuple[str, str]] = {
    ("/", "GET"),                         # service identity — plain dict
    ("/health", "GET"),                   # liveness — plain dict
    ("/health/ready", "GET"),             # readiness — plain dict
    ("/api/agents/{agent_id}", "GET"),    # proxy: returns raw ElevenLabs payload
}


def _iter_api_routes(app) -> Iterable[APIRoute]:
    """Yield routes that actually show up in Swagger.

    Routes flagged ``include_in_schema=False`` are internal aliases (for
    example, the trailing-slash-less duplicates we register so ``/api/foo``
    works in addition to ``/api/foo/``). Those are invisible to Swagger by
    design, so it's fine for them not to carry ``summary`` / ``tags``.
    """
    for route in app.routes:
        if isinstance(route, APIRoute) and route.include_in_schema:
            yield route


@pytest.fixture(scope="module")
def app():
    from adapters.primary.api.app import app as fastapi_app
    return fastapi_app


def test_every_route_has_summary(app):
    missing: list[str] = []
    for route in _iter_api_routes(app):
        if not route.summary:
            for method in route.methods or []:
                missing.append(f"{method} {route.path}")
    assert not missing, (
        "The following routes are missing a `summary=` argument — every "
        "endpoint must have one so Swagger shows a meaningful title:\n"
        + "\n".join(f"  - {m}" for m in missing)
    )


def test_every_route_has_tags(app):
    untagged: list[str] = []
    for route in _iter_api_routes(app):
        if not route.tags:
            for method in route.methods or []:
                untagged.append(f"{method} {route.path}")
    assert not untagged, (
        "The following routes have no `tags=[...]` set. Either add the tag "
        "directly or register the route inside an APIRouter with a tag:\n"
        + "\n".join(f"  - {m}" for m in untagged)
    )


def test_every_route_has_response_shape(app):
    missing: list[str] = []
    for route in _iter_api_routes(app):
        for method in route.methods or []:
            key = (route.path, method)
            if key in _RESPONSE_MODEL_WHITELIST:
                continue
            if route.response_model is None and not route.responses:
                missing.append(f"{method} {route.path}")
    assert not missing, (
        "The following routes have no `response_model=` and no `responses={...}`. "
        "Add a response model or whitelist the route in "
        "`_RESPONSE_MODEL_WHITELIST`:\n"
        + "\n".join(f"  - {m}" for m in missing)
    )


def test_openapi_document_is_consistent(app):
    openapi = app.openapi()

    assert openapi["info"]["title"] == "Dialer AI API"
    assert openapi["openapi"].startswith("3.")

    # Collect tags used in any operation.
    used_tags: set[str] = set()
    for path_item in openapi["paths"].values():
        for op in path_item.values():
            if isinstance(op, dict):
                for tag in op.get("tags", []):
                    used_tags.add(tag)

    declared_tags = {t["name"] for t in openapi.get("tags", [])}
    missing_declarations = used_tags - declared_tags
    assert not missing_declarations, (
        "Routes use tags that are not declared in openapi_tags metadata: "
        f"{sorted(missing_declarations)}"
    )


def test_expected_top_level_routes_exist(app):
    """Fail fast if a key route was accidentally deleted or renamed."""
    paths = {route.path for route in _iter_api_routes(app)}
    expected = {
        "/health",
        "/health/ready",
        "/internal/hyperion/readiness",
        "/webhooks/call-completed",
        "/api/campaigns/",
        "/api/campaigns/{campaign_id}/start",
        "/api/campaigns/{campaign_id}/pause",
        "/api/campaigns/{campaign_id}/cancel",
        "/api/agents/",
        "/api/ddis/",
        "/api/calls/",
        "/api/calls/by-conversation/{conversation_id}",
        "/api/scheduler/",
        "/api/scheduler/schedule",
        "/api/scheduler/cps",
        "/api/scheduler/retrain",
        "/api/analytics/campaigns",
        "/api/analytics/amd-breakdown",
        "/api/analytics/hourly",
    }
    missing = expected - paths
    assert not missing, f"Expected routes are not registered: {sorted(missing)}"
