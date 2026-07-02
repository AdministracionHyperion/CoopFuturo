"""Authentication / authorisation primitives for the Dialer API.

We use stateless JWT tokens (HS256) with the following claims:

    ``sub``  = username
    ``iat``  = issued-at (unix seconds)
    ``exp``  = expiry   (unix seconds)

The admin user is declared via environment variables — one user is enough
for the first iteration. Later we can move to a ``users`` table and add
role-based scopes.

Environment variables (required):

    AUTH_JWT_SECRET          At least 32 bytes of high-entropy data.
    AUTH_ADMIN_USER          Login username.
    AUTH_ADMIN_PASSWORD      Plain-text password — bcrypt-hashed on startup.
    AUTH_JWT_EXPIRES_MIN     Token lifetime in minutes (default 480).
"""

from __future__ import annotations

import logging
import os
import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
#  Constants / config
# ---------------------------------------------------------------------------

JWT_ALGORITHM = "HS256"
DEFAULT_EXPIRES_MIN = 60 * 8  # 8 hours
COOKIE_NAME = "dialer_access_token"

# bcrypt silently truncates anything beyond 72 bytes — make it explicit.
_BCRYPT_MAX_BYTES = 72

# ``auto_error=False`` so we can also accept the cookie when the header is
# absent. FastAPI's HTTPBearer otherwise 403s before we can look at cookies.
_bearer_scheme = HTTPBearer(auto_error=False)

_PROD_ENV_VALUES = {"production", "prod"}
_ENV_KEYS = ("APP_ENV", "ENV", "ENVIRONMENT", "APP_MODE")


def _config_get(config: Mapping[str, Any] | None, key: str, default: str = "") -> str:
    if config is None:
        return os.getenv(key, default)
    value = config.get(key, default)
    return "" if value is None else str(value)


def environment_name(config: Mapping[str, Any] | None = None) -> str:
    for key in _ENV_KEYS:
        value = _config_get(config, key).strip().lower()
        if value:
            return value
    return "development"


def is_production_environment(config: Mapping[str, Any] | None = None) -> bool:
    return environment_name(config) in _PROD_ENV_VALUES


def require_auth_config_for_environment(
    config: Mapping[str, Any] | None = None,
) -> None:
    """Fail startup/config validation when production auth is disabled."""

    if not is_production_environment(config):
        return
    if not _config_get(config, "AUTH_JWT_SECRET").strip():
        raise RuntimeError(
            "AUTH_JWT_SECRET is required when runtime environment is production."
        )


@dataclass(frozen=True)
class AuthConfig:
    """Immutable auth configuration parsed from the environment."""

    jwt_secret: str
    admin_user: str
    admin_password_hash: str
    expires_min: int

    @classmethod
    def from_env(cls) -> Optional["AuthConfig"]:
        return cls.from_mapping(os.environ)
        """Build config from environment. Returns ``None`` if auth is disabled.

        Auth is considered "disabled" when ``AUTH_JWT_SECRET`` is not set —
        this keeps local dev usable without forcing every developer to
        configure credentials. In production the ``.env.prod.example`` marks
        the secret as required so the deployment check catches a missing
        value early.
        """
        secret = os.getenv("AUTH_JWT_SECRET", "").strip()
        if not secret:
            logger.warning(
                "AUTH_JWT_SECRET not set — API runs without authentication. "
                "Never deploy like this publicly."
            )
            return None
        if len(secret) < 32:
            logger.warning(
                "AUTH_JWT_SECRET is only %d chars — use >= 32 for production.",
                len(secret),
            )

        admin_user = os.getenv("AUTH_ADMIN_USER", "admin").strip()
        admin_password = os.getenv("AUTH_ADMIN_PASSWORD", "").strip()
        if not admin_password:
            raise RuntimeError(
                "AUTH_JWT_SECRET is set but AUTH_ADMIN_PASSWORD is missing. "
                "Define both or unset AUTH_JWT_SECRET to disable auth."
            )

        try:
            expires = int(os.getenv("AUTH_JWT_EXPIRES_MIN", DEFAULT_EXPIRES_MIN))
        except ValueError:
            expires = DEFAULT_EXPIRES_MIN

        # Hash the plain-text password once at startup. Bcrypt is slow on
        # purpose (~100ms per hash) so we do not want to do this per-request.
        pw_hash = hash_password(admin_password)

        return cls(
            jwt_secret=secret,
            admin_user=admin_user,
            admin_password_hash=pw_hash,
            expires_min=expires,
        )

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> Optional["AuthConfig"]:
        """Build auth config from an explicit runtime config mapping."""

        require_auth_config_for_environment(values)
        secret = _config_get(values, "AUTH_JWT_SECRET").strip()
        if not secret:
            logger.warning(
                "AUTH_JWT_SECRET not set; API runs without authentication. "
                "Never deploy like this publicly."
            )
            return None
        if len(secret) < 32:
            logger.warning(
                "AUTH_JWT_SECRET is only %d chars; use >= 32 for production.",
                len(secret),
            )

        admin_user = _config_get(values, "AUTH_ADMIN_USER", "admin").strip()
        admin_password = _config_get(values, "AUTH_ADMIN_PASSWORD").strip()
        if not admin_password:
            raise RuntimeError(
                "AUTH_JWT_SECRET is set but AUTH_ADMIN_PASSWORD is missing. "
                "Define both or unset AUTH_JWT_SECRET to disable auth."
            )

        try:
            expires = int(
                _config_get(values, "AUTH_JWT_EXPIRES_MIN", str(DEFAULT_EXPIRES_MIN))
            )
        except ValueError:
            expires = DEFAULT_EXPIRES_MIN

        return cls(
            jwt_secret=secret,
            admin_user=admin_user,
            admin_password_hash=hash_password(admin_password),
            expires_min=expires,
        )


# ---------------------------------------------------------------------------
#  Password utilities
# ---------------------------------------------------------------------------


def _encode(plain: str) -> bytes:
    """Normalise a password to the bcrypt-safe byte length.

    bcrypt refuses passwords longer than 72 bytes. Rather than asking the
    caller to truncate, we truncate here and document the limit. 72 bytes
    is plenty for any realistic passphrase.
    """
    raw = plain.encode("utf-8")
    return raw[:_BCRYPT_MAX_BYTES]


def hash_password(plain: str) -> str:
    """Return a bcrypt hash (``$2b$...``) of ``plain``.

    The returned string is ASCII-safe so it can be stored in env files or
    text columns without escaping.
    """
    hashed = bcrypt.hashpw(_encode(plain), bcrypt.gensalt())
    return hashed.decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    """Return True iff ``plain`` matches the bcrypt ``hashed`` value.

    ``bcrypt.checkpw`` is already constant-time. Any exception while parsing
    a malformed hash is treated as a mismatch.
    """
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(_encode(plain), hashed.encode("ascii"))
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
#  Token issuance / verification
# ---------------------------------------------------------------------------


def create_access_token(username: str, config: AuthConfig) -> tuple[str, int]:
    """Issue a signed JWT for ``username`` and return ``(token, expires_in_sec)``."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=config.expires_min)
    payload = {
        "sub": username,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, config.jwt_secret, algorithm=JWT_ALGORITHM)
    expires_in = config.expires_min * 60
    return token, expires_in


def decode_access_token(token: str, config: AuthConfig) -> Optional[str]:
    """Decode the JWT and return the subject (username) or ``None`` if invalid."""
    try:
        payload = jwt.decode(token, config.jwt_secret, algorithms=[JWT_ALGORITHM])
    except JWTError as exc:
        logger.debug("JWT decode failed: %s", exc)
        return None
    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub:
        return None
    return sub


# ---------------------------------------------------------------------------
#  FastAPI dependency
# ---------------------------------------------------------------------------


def _extract_token(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials],
) -> Optional[str]:
    """Return the raw JWT, preferring the ``Authorization`` header.

    Falls back to the ``dialer_access_token`` HttpOnly cookie so the WebApp
    does not have to juggle the header itself.
    """
    if creds and creds.scheme.lower() == "bearer" and creds.credentials:
        return creds.credentials
    return request.cookies.get(COOKIE_NAME)


def get_current_user(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> str:
    """Resolve the authenticated username or raise 401.

    Attached to protected routes via ``Depends(get_current_user)``. When auth
    is disabled (``AuthConfig`` missing at startup), returns a constant
    ``"anonymous"`` so existing code keeps working.
    """
    config: Optional[AuthConfig] = getattr(request.app.state, "auth_config", None)
    if config is None:
        runtime_config = getattr(request.app.state, "runtime_config", None)
        if is_production_environment(runtime_config):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Authentication is required in production but is not configured.",
            )
        return "anonymous"

    token = _extract_token(request, creds)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    username = decode_access_token(token, config)
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return username


# ---------------------------------------------------------------------------
#  Helper for local dev / tests
# ---------------------------------------------------------------------------


def generate_secret(bytes_: int = 32) -> str:
    """Return a URL-safe random secret. Useful for ``.env`` bootstrapping."""
    return secrets.token_urlsafe(bytes_)
