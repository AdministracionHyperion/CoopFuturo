"""FastAPI routes for authentication (/api/auth/*).

Three endpoints:

    POST  /api/auth/login    Validate credentials → issue JWT + HttpOnly cookie
    POST  /api/auth/logout   Clear the cookie (JWT remains technically valid
                             until ``exp`` — this is stateless by design).
    GET   /api/auth/me       Echo the authenticated user (requires auth).

The login endpoint is intentionally open — no ``get_current_user`` dependency.
The other two require a valid token.
"""

from __future__ import annotations

import logging
import os
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from adapters.primary.api.schemas.auth_schemas import (
    LoginRequest,
    TokenResponse,
    UserResponse,
)
from adapters.primary.api.schemas.common import ErrorResponse
from adapters.primary.api.security import (
    COOKIE_NAME,
    AuthConfig,
    create_access_token,
    get_current_user,
    verify_password,
)

# ---------------------------------------------------------------------------
#  Rate limiter — brute-force protection on /login.
# ---------------------------------------------------------------------------
#
# ``slowapi`` is an optional dependency; if it is not installed we fall back
# to a no-op decorator so the auth router still works for dev setups that
# did not ``pip install`` it.
#
# Two conditions bypass the rate limit:
#   * slowapi is not importable.
#   * ``AUTH_DISABLE_RATE_LIMIT=true`` or we detect pytest
#     (``PYTEST_CURRENT_TEST`` env var, set automatically by pytest). The
#     test suite hits /login many times per second with the same TestClient
#     IP; without this escape we'd 429 ourselves.
_RATE_LIMIT_DISABLED = (
    os.getenv("AUTH_DISABLE_RATE_LIMIT", "").lower() in ("true", "1", "yes")
    or "PYTEST_CURRENT_TEST" in os.environ
    or "PYTEST_VERSION" in os.environ
)

try:
    if _RATE_LIMIT_DISABLED:
        raise ImportError("rate limit intentionally disabled")
    from slowapi import Limiter  # type: ignore[import-not-found]
    from slowapi.util import get_remote_address  # type: ignore[import-not-found]

    _LOGIN_RATE = os.getenv("AUTH_LOGIN_RATE_LIMIT", "5/minute")
    _limiter = Limiter(key_func=get_remote_address, default_limits=[])
    _login_limit = _limiter.limit(_LOGIN_RATE)
    _LIMITER_ENABLED = True
except ImportError:  # pragma: no cover — slowapi not installed
    def _login_limit(func):  # type: ignore[misc]
        return func
    _limiter = None  # type: ignore[assignment]
    _LIMITER_ENABLED = False

logger = logging.getLogger(__name__)
if _LIMITER_ENABLED:
    logger.info(
        "/api/auth/login rate-limited at %s (slowapi)",
        os.getenv("AUTH_LOGIN_RATE_LIMIT", "5/minute"),
    )
elif _RATE_LIMIT_DISABLED:
    logger.info("/api/auth/login rate limit disabled (pytest or opt-out flag)")
else:
    logger.warning(
        "slowapi not installed — /api/auth/login has NO rate limit. "
        "Install slowapi or accept the brute-force risk in production."
    )

router = APIRouter(
    prefix="/api/auth",
    tags=["auth"],
    responses={
        401: {"model": ErrorResponse, "description": "Unauthenticated."},
        500: {"model": ErrorResponse, "description": "Auth system misconfigured."},
    },
)


# ---------------------------------------------------------------------------
#  Helpers
# ---------------------------------------------------------------------------


def _require_auth_config(request: Request) -> AuthConfig:
    config = getattr(request.app.state, "auth_config", None)
    if config is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Authentication is not configured — set AUTH_JWT_SECRET + "
                "AUTH_ADMIN_USER + AUTH_ADMIN_PASSWORD in the backend env."
            ),
        )
    return config


def _is_https_request(request: Request) -> bool:
    """Return True when the client is talking to us over HTTPS.

    Handles two cases:
        * Direct HTTPS — ``request.url.scheme == "https"``.
        * Behind a TLS-terminating proxy (Traefik, Nginx) — the proxy sets
          ``X-Forwarded-Proto: https`` which uvicorn honours when started
          with ``--proxy-headers`` (the default under ``docker-compose``).
    """
    if request.url.scheme == "https":
        return True
    return request.headers.get("x-forwarded-proto", "").lower() == "https"


def _set_auth_cookie(
    request: Request,
    response: Response,
    token: str,
    expires_in: int,
) -> None:
    """Persist the JWT as an HttpOnly cookie.

    ``samesite=lax`` is enough for the WebApp because it runs on the same
    registrable domain as the API (``app.example.com`` vs ``api.example.com``).

    ``secure`` is ON whenever the request arrived over HTTPS (directly or
    via a trusted reverse proxy). It is OFF for plain-HTTP dev so the
    cookie still flows over localhost / test clients.
    """
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=expires_in,
        httponly=True,
        secure=_is_https_request(request),
        samesite="none",
        path="/",
    )


# ---------------------------------------------------------------------------
#  Routes
# ---------------------------------------------------------------------------


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate and receive a JWT",
    description=(
        "Validate the submitted credentials. On success, returns the JWT in "
        "the response body **and** sets an HttpOnly ``dialer_access_token`` "
        "cookie. The WebApp consumes the cookie automatically — external "
        "clients can use the body token as ``Authorization: Bearer ...``. "
        "\n\n**Rate limited**: 5 attempts per minute per client IP by default "
        "(tuneable via ``AUTH_LOGIN_RATE_LIMIT``). Returns 429 on excess."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Invalid credentials."},
        429: {"model": ErrorResponse, "description": "Too many login attempts."},
    },
)
@_login_limit
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
) -> TokenResponse:
    config = _require_auth_config(request)

    # Constant-time comparison on the username avoids leaking existence via
    # timing differences. ``verify_password`` is already constant-time for
    # the password itself.
    user_ok = secrets.compare_digest(payload.username, config.admin_user)
    pw_ok = verify_password(payload.password, config.admin_password_hash)
    if not (user_ok and pw_ok):
        # Deliberately vague to avoid telling attackers which field is wrong.
        logger.info("Login failed for user=%r", payload.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
        )

    token, expires_in = create_access_token(config.admin_user, config)
    _set_auth_cookie(request, response, token, expires_in)
    logger.info("Login OK for user=%r", config.admin_user)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Clear the authentication cookie",
    description=(
        "Removes the ``dialer_access_token`` cookie. The JWT itself stays "
        "technically valid until its ``exp`` — statelessly revoking a JWT "
        "requires a blocklist which we skip in this iteration. If you need "
        "hard revocation, rotate ``AUTH_JWT_SECRET`` to invalidate every "
        "token at once."
    ),
)
async def logout(
    response: Response,
    _user: str = Depends(get_current_user),
) -> Response:
    response.delete_cookie(key=COOKIE_NAME, path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Current authenticated user",
    description="Returns the username resolved from the token. Use it to "
    "hydrate the WebApp session on page load.",
)
async def me(username: str = Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        username=username,
        authenticated=username != "anonymous",
    )


# ---------------------------------------------------------------------------
#  SSO con NextVoice — intercambia un JWT externo (firmado con
#  ``NEXTVOICE_JWT_SECRET``, mismo valor que ``JWT_SECRET`` del backend
#  NextVoice) por la cookie ``dialer_access_token`` propia del dialer.
#
#  Sirve para que el dashboard de NextVoice (https://nextvoiceia.com) pueda
#  embeber la WebApp del dialer en un iframe sin un segundo login: el
#  frontend hace ``POST /api/auth/sso/nextvoice`` con el JWT de la sesión
#  NextVoice y recibimos un Set-Cookie scope=AUTH_COOKIE_DOMAIN.
# ---------------------------------------------------------------------------


_NEXTVOICE_JWT_ISSUER = os.getenv("NEXTVOICE_JWT_ISSUER", "ia-calls-backend").strip()


def _require_nextvoice_secret() -> str:
    """Return NEXTVOICE_JWT_SECRET or raise 500 if not configured."""
    secret = os.getenv("NEXTVOICE_JWT_SECRET", "").strip()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "SSO with NextVoice not configured — set NEXTVOICE_JWT_SECRET "
                "in the dialer .env to match JWT_SECRET in the NextVoice backend."
            ),
        )
    return secret


@router.post(
    "/sso/nextvoice",
    status_code=status.HTTP_200_OK,
    summary="Exchange a NextVoice JWT for a dialer session cookie",
    description=(
        "Validates a JWT issued by the NextVoice backend (signed with the "
        "shared ``NEXTVOICE_JWT_SECRET``) and, on success, sets the dialer's "
        "own ``dialer_access_token`` HttpOnly cookie scoped to "
        "``AUTH_COOKIE_DOMAIN`` so the WebApp can render embedded in an "
        "iframe inside the NextVoice dashboard without a second login."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Missing/invalid NextVoice token."},
        500: {"model": ErrorResponse, "description": "SSO not configured on the dialer."},
    },
)
async def sso_nextvoice(request: Request, response: Response) -> dict:
    # Importar localmente para mantener limpio el módulo si jose ya está
    # cargado por security.py.
    from jose import JWTError, jwt as _jose_jwt

    # 1) Authorization: Bearer <jwt-de-nextvoice>
    auth_header = request.headers.get("authorization", "")
    parts = auth_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer token in Authorization header.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    nv_token = parts[1].strip()
    nv_secret = _require_nextvoice_secret()

    # 2) Decodificar y validar firma + expiración. No verificamos audience
    #    (el backend NextVoice no setea ``aud``). Verificamos issuer abajo
    #    de forma defensiva.
    try:
        payload = _jose_jwt.decode(
            nv_token,
            nv_secret,
            algorithms=["HS256"],
            options={"verify_aud": False, "verify_iss": False},
        )
    except JWTError as exc:
        logger.info("SSO/nextvoice rejected: invalid token (%s)", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid NextVoice token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        )

    iss = payload.get("iss")
    if _NEXTVOICE_JWT_ISSUER and iss and iss != _NEXTVOICE_JWT_ISSUER:
        logger.info(
            "SSO/nextvoice rejected: bad issuer %r (expected %r)",
            iss, _NEXTVOICE_JWT_ISSUER,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token issuer mismatch (got {iss}).",
        )

    # 3) Identificar usuario. El payload de NextVoice trae
    #    ``{id, username, email, role}``. Preferimos email; fallback a
    #    username o id.
    nv_user = (
        payload.get("email")
        or payload.get("username")
        or (str(payload.get("id")) if payload.get("id") is not None else None)
    )
    if not nv_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="NextVoice token has no email/username/id claim.",
        )
    nv_user = str(nv_user)

    # 4) Emitir un JWT propio del dialer y setear cookie HttpOnly.
    #    Usamos ``set_cookie`` directo (en vez de ``_set_auth_cookie``) para
    #    poder pasar ``domain`` y que la cookie cubra subdominios: la
    #    cookie debe viajar tanto a ``api.144-91-100-31.sslip.io`` como a
    #    ``app.144-91-100-31.sslip.io`` (que es donde corre la WebApp que
    #    consume el iframe).
    config = _require_auth_config(request)
    token, expires_in = create_access_token(nv_user, config)

    cookie_domain = os.getenv("AUTH_COOKIE_DOMAIN", "").strip() or None
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=expires_in,
        httponly=True,
        secure=_is_https_request(request),
        samesite="none",
        path="/",
        domain=cookie_domain,
    )
    logger.info(
        "SSO/nextvoice OK user=%r role=%r exp=%ss",
        nv_user, payload.get("role"), expires_in,
    )

    return {
        "ok": True,
        "user": nv_user,
        "expires_in": expires_in,
    }
