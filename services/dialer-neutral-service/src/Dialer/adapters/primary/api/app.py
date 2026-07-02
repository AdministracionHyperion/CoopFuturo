"""FastAPI application — REST API and webhook receiver.

Startup lifecycle:
    1. Load .env into a plain dict.
    2. Build the DI ``Container`` (aiohttp session, DB pool, adapters,
       AMD client, use cases).
    3. Wire the webhook and campaign routers with the live dependencies.
    4. On shutdown close the session and DB pool gracefully.

If the environment does not have the full set of credentials (local dev),
the container degrades gracefully — missing adapters are simply None and
their routes return 503. See ``container.py`` for the degradation logic.
"""

from __future__ import annotations

import logging
import os
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

_root = Path(__file__).resolve().parent.parent.parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from adapters.primary.api.routes.agents import (  # noqa: E402
    router as agents_router,
    set_dependencies as set_agents_deps,
)
from adapters.primary.api.routes.analytics import (  # noqa: E402
    router as analytics_router,
    set_dependencies as set_analytics_deps,
)
from adapters.primary.api.routes.auth import router as auth_router  # noqa: E402
from adapters.primary.api.routes.calls import (  # noqa: E402
    router as calls_router,
    set_dependencies as set_calls_deps,
)
from adapters.primary.api.routes.campaigns import (  # noqa: E402
    router as campaigns_router,
    set_dependencies as set_campaign_deps,
)
from adapters.primary.api.routes.ddis import (  # noqa: E402
    router as ddis_router,
    set_dependencies as set_ddis_deps,
)
from adapters.primary.api.routes.demo import (  # noqa: E402
    router as demo_router,
    set_dependencies as set_demo_deps,
)
from adapters.primary.api.routes.internal_hyperion import (  # noqa: E402
    close_internal_hyperion_idempotency_store,
    configure_internal_hyperion_idempotency_store,
    router as internal_hyperion_router,
)
from adapters.primary.api.routes.internal_dialer import (  # noqa: E402
    router as internal_dialer_router,
)
from adapters.primary.api.routes.internal_post_call_webhooks import (  # noqa: E402
    close_provider_webhook_event_store,
    configure_provider_webhook_event_store,
    router as internal_post_call_webhooks_router,
)
from adapters.primary.api.routes.internal_whatsapp import (  # noqa: E402
    router as internal_whatsapp_router,
    set_whatsapp_dependencies,
)
from adapters.primary.api.routes.scheduler import (  # noqa: E402
    router as scheduler_router,
    set_dependencies as set_scheduler_deps,
)
from adapters.primary.api.routes.webhooks import (  # noqa: E402
    router as webhooks_router,
    set_outcome_use_case,
)
from adapters.primary.api.security import (  # noqa: E402
    AuthConfig,
    get_current_user,
    require_auth_config_for_environment,
)
from container import Container  # noqa: E402

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("dialer.api")


# ---------------------------------------------------------------------------
#  Sentry \u2014 optional error reporting.
# ---------------------------------------------------------------------------
#
# Sentry is wired only when ``SENTRY_DSN`` is set. Using the FastAPI
# integration automatically captures unhandled exceptions + HTTP context.
# ``traces_sample_rate=0.1`` collects 10% of transactions \u2014 enough for
# performance insights without blowing the quota.
_sentry_dsn = os.getenv("SENTRY_DSN", "").strip()
if _sentry_dsn:
    try:
        import sentry_sdk  # type: ignore[import-not-found]
        from sentry_sdk.integrations.fastapi import FastApiIntegration  # type: ignore[import-not-found]
        from sentry_sdk.integrations.asyncio import AsyncioIntegration  # type: ignore[import-not-found]

        sentry_sdk.init(
            dsn=_sentry_dsn,
            environment=os.getenv("APP_ENV", "development"),
            release=os.getenv("APP_VERSION", "2.0.0"),
            traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.1")),
            send_default_pii=False,  # never forward user IPs / auth headers
            integrations=[FastApiIntegration(), AsyncioIntegration()],
        )
        logger.info("Sentry enabled (env=%s)", os.getenv("APP_ENV", "development"))
    except ImportError:
        logger.warning("sentry_sdk not installed \u2014 SENTRY_DSN ignored")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Sentry init failed: %s", exc)


def _load_config() -> dict:
    """Load environment variables from ``.env`` if present, else from os.environ."""
    env_path = _root / ".env"
    if env_path.exists():
        try:
            from dotenv import dotenv_values
            values = dotenv_values(str(env_path))
            # Merge with os.environ so Docker / systemd overrides win.
            merged = {**values, **os.environ}
            return {k: v for k, v in merged.items() if v is not None}
        except ImportError:
            logger.warning("python-dotenv not installed — reading os.environ only")
    return dict(os.environ)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Build the DI container on startup, tear it down on shutdown."""
    config = _load_config()
    app.state.runtime_config = config

    # ----- Auth ---------------------------------------------------------
    # Load auth config. When ``AUTH_JWT_SECRET`` is not set, ``from_env``
    # returns ``None`` and ``get_current_user`` falls through to anonymous —
    # preserving the legacy open-API behaviour for local dev.
    # Propagate the auth env vars so AuthConfig.from_env() sees them (since
    # _load_config() is only in app state, not os.environ on Windows).
    require_auth_config_for_environment(config)
    for key in (
        "AUTH_JWT_SECRET",
        "AUTH_ADMIN_USER",
        "AUTH_ADMIN_PASSWORD",
        "AUTH_JWT_EXPIRES_MIN",
    ):
        if key in config and config[key] is not None:
            os.environ.setdefault(key, str(config[key]))
    app.state.auth_config = AuthConfig.from_mapping(config)
    if app.state.auth_config is None:
        logger.warning("API starting with auth DISABLED — for local dev only.")
    else:
        logger.info(
            "API auth ENABLED — admin user=%r, token lifetime=%d min",
            app.state.auth_config.admin_user,
            app.state.auth_config.expires_min,
        )

    # ----- Container ----------------------------------------------------
    container = Container(config)

    await container.init()
    app.state.container = container
    await configure_internal_hyperion_idempotency_store(config)
    await configure_provider_webhook_event_store(config, container.db_pool)

    # Wire every router with the live dependencies from the container.
    # Each router degrades to 503 when its dependency is None, so partial
    # configurations still produce a usable Swagger UI.
    if container.record_call_outcome_use_case is not None:
        set_outcome_use_case(container.record_call_outcome_use_case)
        logger.info("webhooks router ← RecordCallOutcomeUseCase")
    else:
        logger.warning(
            "RecordCallOutcomeUseCase not available — /webhooks will accept but not process"
        )

    # Wire the campaigns router with the full container so /start can
    # build a CallDispatcher on demand (via container.build_dispatcher()).
    # /stats aggregates counters across every dispatcher launched here.
    set_campaign_deps(container.campaign_repo, container)
    # The agents router also needs the phone repo so it can compute
    # ``phone_count`` per agent from ``/convai/phone-numbers`` (EL's
    # ``/convai/agents`` summary drops the assigned numbers).
    set_agents_deps(container.agent_repo, container.phone_repo)
    set_ddis_deps(container.phone_repo)
    set_calls_deps(container.call_repo)
    set_scheduler_deps(container.scheduler)
    set_analytics_deps(container.db_pool)
    set_whatsapp_dependencies(container.whatsapp_notifier, container.whatsapp_readiness)
    # Public demo endpoint — pulls its own config from the container's
    # config dict, so we only hand it the container reference.
    set_demo_deps(container)
    logger.info(
        "routers wired — campaigns=%s agents=%s ddis=%s calls=%s scheduler=%s analytics=%s",
        bool(container.campaign_repo),
        bool(container.agent_repo),
        bool(container.phone_repo),
        bool(container.call_repo),
        bool(container.scheduler),
        bool(container.db_pool),
    )

    try:
        yield
    finally:
        logger.info("Shutting down container")
        await close_provider_webhook_event_store()
        await close_internal_hyperion_idempotency_store()
        await container.shutdown()


_TAGS_METADATA = [
    {"name": "meta", "description": "Service identity, liveness and readiness probes."},
    {
        "name": "auth",
        "description": (
            "Login / logout and current-user lookup. Uses HS256 JWT stored in "
            "an HttpOnly ``dialer_access_token`` cookie (or sent as a bearer "
            "token). All ``/api/*`` routes require authentication — webhooks "
            "and health probes do not."
        ),
    },
    {"name": "webhooks", "description": "Post-call webhooks from ElevenLabs."},
    {"name": "demo", "description": "Public demo endpoint protected by demo API key."},
    {
        "name": "campaigns",
        "description": "Campaign lifecycle — create, list, start, pause, cancel.",
    },
    {
        "name": "agents",
        "description": "Read-only proxy over the ElevenLabs agents catalog.",
    },
    {
        "name": "ddis",
        "description": (
            "DDI / phone-number management. List and import SIP numbers "
            "into ElevenLabs."
        ),
    },
    {
        "name": "calls",
        "description": "Per-call records, enriched with AMD classification metadata.",
    },
    {
        "name": "scheduler",
        "description": (
            "ML-driven CPS scheduler (Colombia-aware baseline + online learning)."
        ),
    },
    {
        "name": "analytics",
        "description": (
            "Aggregations for dashboards — per-campaign stats, AMD breakdowns, "
            "hourly throughput."
        ),
    },
    {
        "name": "internal",
        "description": "Internal dialer contracts. Dry-run only; live dispatch blocked.",
    },
]


# ---------------------------------------------------------------------------
#  Production hardening — toggles driven by environment variables.
# ---------------------------------------------------------------------------
#
# ``APP_ENV`` classifies the runtime. Anything different from ``development``
# is treated as "hardened" — /docs is hidden, CORS is strict, etc.
_APP_ENV = os.getenv("APP_ENV", "development").lower()
_IS_PROD = _APP_ENV in ("production", "prod")

# Swagger UI, ReDoc and the raw OpenAPI spec are powerful reconnaissance
# tools for attackers. We expose them only when ``EXPOSE_DOCS=true`` or
# when running outside production. Operators who need the spec in prod can
# ``docker exec`` in and hit them on localhost — or set the flag explicitly.
_EXPOSE_DOCS = os.getenv("EXPOSE_DOCS", "").lower() in ("true", "1", "yes", "on") \
    or not _IS_PROD

# CORS — build the allow-list up front so we can fail the app at import time
# if the production setting is insecure. Split on commas, trim whitespace,
# drop empty entries.
_cors_raw = os.getenv("CORS_ALLOWED_ORIGINS", "").strip()
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]
if _IS_PROD:
    if not _cors_origins or "*" in _cors_origins:
        raise RuntimeError(
            "CORS_ALLOWED_ORIGINS must be an explicit comma-separated list "
            "(no '*') when APP_ENV=production. Got %r." % _cors_raw
        )
elif not _cors_origins:
    # Dev default — typical Next.js local setup.
    _cors_origins = ["http://localhost:3000"]


app = FastAPI(
    title="Dialer AI API",
    description=(
        "High-throughput AI dialer system.\n\n"
        "**Integrations**\n"
        "- **ElevenLabs Conversational AI** over SIP trunk for the actual dial-out.\n"
        "- **ASR Microservice** (`:5000`) for DDI selection via Thompson Sampling "
        "and post-call feedback. See its own Swagger at `http://localhost:5000/docs`.\n"
        "- **AMD Microservice** (optional, controlled by `AMD_ENABLED`) for "
        "answering-machine detection on the recorded audio.\n"
        "- **Colombia Ley 2300 compliance**: 7am-7pm Mon-Fri, 8am-3pm Sat, no "
        "Sundays/holidays, max 2 calls/number/week. A dev-only `COMPLIANCE_BYPASS` "
        "flag is honoured; the service logs a loud WARNING at startup when on.\n\n"
        "**End-to-end call flow**\n"
        "1. `POST /api/campaigns/` creates a draft campaign.\n"
        "2. `POST /api/campaigns/{id}/contacts` uploads the CSV/XLSX.\n"
        "3. `POST /api/campaigns/{id}/start` wakes up a `CallDispatcher` that, per "
        "contact, asks ASR for a DDI, dials via ElevenLabs, and persists the Call row.\n"
        "4. ElevenLabs notifies `POST /webhooks/call-completed` when the call ends; "
        "the Dialer classifies the outcome, persists audio/transcript, updates the "
        "Call row, and publishes feedback to ASR so Thompson Sampling learns.\n\n"
        "**Auth**: JWT (HS256) via `/api/auth/login`. The token is set as "
        "an HttpOnly cookie or returned for `Authorization: Bearer` usage. "
        "Health probes and webhooks (HMAC-signed) stay public — every other "
        "`/api/*` endpoint returns 401 without a valid token."
    ),
    version="2.0.0",
    contact={"name": "Zelioh platform team"},
    openapi_tags=_TAGS_METADATA,
    lifespan=lifespan,
    # Disable FastAPI's trailing-slash 307. The Next.js proxy rewrite
    # strips trailing slashes before forwarding (Next bug / quirk), so a
    # 307 would loop through the browser. Listing endpoints register both
    # ``""`` and ``"/"`` explicitly so every client works.
    redirect_slashes=False,
    # Swagger / ReDoc / OpenAPI JSON — None turns them off entirely.
    docs_url="/docs" if _EXPOSE_DOCS else None,
    redoc_url="/redoc" if _EXPOSE_DOCS else None,
    openapi_url="/openapi.json" if _EXPOSE_DOCS else None,
)

logger.info(
    "App launching: env=%s, docs=%s, cors_origins=%s",
    _APP_ENV,
    "exposed" if _EXPOSE_DOCS else "hidden",
    _cors_origins,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)

# Wire the SlowAPI limiter used by /api/auth/login. The limiter is created
# inside ``routes.auth`` so the decorator works even if slowapi is missing;
# here we just publish it on ``app.state`` and register the 429 handler.
try:
    from slowapi.errors import RateLimitExceeded  # type: ignore[import-not-found]
    from slowapi import _rate_limit_exceeded_handler  # type: ignore[import-not-found]
    from adapters.primary.api.routes.auth import _limiter as _auth_limiter  # noqa: E402

    if _auth_limiter is not None:
        app.state.limiter = _auth_limiter
        app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
        logger.info("slowapi limiter wired for /api/auth/login")
except ImportError:
    logger.info("slowapi not installed \u2014 auth rate limiting disabled")

# Auth and webhooks must stay open.
#   * ``auth_router``     — is the login endpoint itself.
#   * ``webhooks_router`` — called by ElevenLabs; uses HMAC / IP allow-list,
#                            not JWT. Protect separately in the webhook layer.
app.include_router(auth_router)
app.include_router(webhooks_router)
# Public demo endpoint — authenticated via X-Demo-Api-Key header, not JWT.
# Kept outside _PROTECTED on purpose so customer websites can call it.
app.include_router(demo_router)

# Everything below requires a valid JWT (or the anonymous fallback if
# ``AUTH_JWT_SECRET`` is not set). The dependency is attached at the router
# level so every sub-route inherits it without boilerplate.
_PROTECTED = [Depends(get_current_user)]
app.include_router(campaigns_router, dependencies=_PROTECTED)
app.include_router(agents_router, dependencies=_PROTECTED)
app.include_router(ddis_router, dependencies=_PROTECTED)
app.include_router(calls_router, dependencies=_PROTECTED)
app.include_router(scheduler_router, dependencies=_PROTECTED)
app.include_router(analytics_router, dependencies=_PROTECTED)
app.include_router(internal_dialer_router, dependencies=_PROTECTED)
app.include_router(internal_hyperion_router, dependencies=_PROTECTED)
app.include_router(internal_post_call_webhooks_router, dependencies=_PROTECTED)
app.include_router(internal_whatsapp_router, dependencies=_PROTECTED)


@app.get("/", tags=["meta"], summary="Service identity")
async def root():
    return {
        "name": "Dialer AI",
        "version": app.version,
        "docs": "/docs",
        "redoc": "/redoc",
        "openapi": "/openapi.json",
    }


@app.get("/health", tags=["meta"], summary="Liveness probe")
async def health():
    """Returns 200 as long as the FastAPI process is accepting traffic.

    For a deeper readiness probe including DB and AMD, see
    ``/health/ready`` (to be added).
    """
    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/health/ready", tags=["meta"], summary="Readiness probe")
async def readiness():
    """Check that downstream dependencies (DB, AMD) are reachable."""
    container: Container = app.state.container  # type: ignore[assignment]
    amd_ok = False
    if container.machine_detector is not None:
        try:
            amd_ok = await container.machine_detector.health()
        except Exception:  # noqa: BLE001
            amd_ok = False
    db_ok = container.db_pool is not None
    ready = db_ok  # AMD is optional; DB is mandatory for readiness.
    return {
        "ready": ready,
        "db": "up" if db_ok else "down",
        "amd": "up" if amd_ok else "down_or_disabled",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
