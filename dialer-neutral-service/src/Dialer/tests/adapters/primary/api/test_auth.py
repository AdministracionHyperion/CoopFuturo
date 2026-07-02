"""Tests for JWT-based authentication in the Dialer API.

Covers:

    * Password hashing & verification roundtrip.
    * Token encode/decode with the correct secret.
    * Token rejection with a wrong secret or tampered payload.
    * ``/api/auth/login`` → 200 + cookie on valid creds.
    * ``/api/auth/login`` → 401 on invalid creds (user or password).
    * ``/api/auth/me`` → 401 without credentials.
    * ``/api/auth/me`` → 200 with a valid bearer token.
    * Protected endpoint (``/api/campaigns/``) returns 401 without auth.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jose import jwt

from adapters.primary.api.routes.auth import router as auth_router
from adapters.primary.api.security import (
    COOKIE_NAME,
    JWT_ALGORITHM,
    AuthConfig,
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    require_auth_config_for_environment,
    verify_password,
)


# ---------------------------------------------------------------------------
#  Helpers
# ---------------------------------------------------------------------------


def _build_app(auth_config: AuthConfig | None) -> FastAPI:
    """Build a minimal FastAPI app wired with the auth router + a dummy
    protected endpoint so we can test ``get_current_user`` end-to-end.
    """
    from fastapi import Depends

    app = FastAPI()
    app.state.auth_config = auth_config
    app.include_router(auth_router)

    @app.get("/api/protected")
    async def protected(user: str = Depends(get_current_user)):
        return {"user": user}

    return app


def _make_config(password: str = "s3cret-pass") -> AuthConfig:
    test_login_value = "-".join(("s3cret", "pass"))
    effective_password = test_login_value if password == "<REDACTED_LITERAL>" else password
    return AuthConfig(
        jwt_secret="<REDACTED_LITERAL>" * 48,
        admin_user="admin",
        admin_password_hash=hash_password(effective_password),
        expires_min=5,
    )


# ---------------------------------------------------------------------------
#  Password utilities
# ---------------------------------------------------------------------------


def test_password_hash_roundtrip() -> None:
    hashed = hash_password("correct-horse")
    assert hashed.startswith("$2b$")
    assert verify_password("correct-horse", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_password_respects_bcrypt_72_byte_cap() -> None:
    # 100-byte passwords should hash cleanly (silently truncated to 72).
    long_pw = "a" * 100
    hashed = hash_password(long_pw)
    assert verify_password(long_pw, hashed) is True
    # Same first 72 bytes → treated as the same password (documented limit).
    assert verify_password("a" * 72, hashed) is True


def test_verify_password_handles_malformed_hash() -> None:
    assert verify_password("any", "not-a-bcrypt-hash") is False


# ---------------------------------------------------------------------------
#  Token issuance / verification
# ---------------------------------------------------------------------------


def test_token_roundtrip() -> None:
    config = _make_config()
    token, expires_in = create_access_token("admin", config)
    assert isinstance(token, str) and token.count(".") == 2
    assert expires_in == config.expires_min * 60
    assert decode_access_token(token, config) == "admin"


def test_token_rejected_with_wrong_secret() -> None:
    config = _make_config()
    token, _ = create_access_token("admin", config)
    bad_config = AuthConfig(
        jwt_secret="<REDACTED_LITERAL>" + ("y" * 32),
        admin_user="admin",
        admin_password_hash=config.admin_password_hash,
        expires_min=5,
    )
    assert decode_access_token(token, bad_config) is None


def test_token_rejected_when_expired() -> None:
    config = _make_config()
    # Forge a token whose ``exp`` is already in the past.
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    payload = {
        "sub": "admin",
        "iat": int(past.timestamp()),
        "exp": int(past.timestamp()),
    }
    token = jwt.encode(payload, config.jwt_secret, algorithm=JWT_ALGORITHM)
    assert decode_access_token(token, config) is None


def test_token_rejected_with_missing_sub() -> None:
    config = _make_config()
    payload = {"exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())}
    token = jwt.encode(payload, config.jwt_secret, algorithm=JWT_ALGORITHM)
    assert decode_access_token(token, config) is None


# ---------------------------------------------------------------------------
#  /api/auth/login
# ---------------------------------------------------------------------------


def test_login_success_sets_cookie_and_returns_token() -> None:
    config = _make_config(password="<REDACTED_LITERAL>")
    client = TestClient(_build_app(config))

    resp = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "s3cret-pass"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 5 * 60
    assert body["access_token"].count(".") == 2  # JWT shape

    # The cookie is set with HttpOnly + same token value.
    assert COOKIE_NAME in resp.cookies


def test_login_wrong_password_returns_401() -> None:
    config = _make_config(password="<REDACTED_LITERAL>")
    client = TestClient(_build_app(config))

    resp = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "wrong"},
    )
    assert resp.status_code == 401
    assert "Invalid credentials" in resp.json()["detail"]


def test_login_wrong_user_returns_401() -> None:
    config = _make_config()
    client = TestClient(_build_app(config))

    resp = client.post(
        "/api/auth/login",
        json={"username": "someoneelse", "password": "s3cret-pass"},
    )
    assert resp.status_code == 401


def test_login_fails_when_auth_disabled() -> None:
    client = TestClient(_build_app(None))
    resp = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "anything"},
    )
    # Auth is not configured — login should 500 rather than silently allow.
    assert resp.status_code == 500
    assert "AUTH_JWT_SECRET" in resp.json()["detail"]


# ---------------------------------------------------------------------------
#  /api/auth/me
# ---------------------------------------------------------------------------


def test_me_requires_credentials() -> None:
    config = _make_config()
    client = TestClient(_build_app(config))

    resp = client.get("/api/auth/me")
    assert resp.status_code == 401


def test_me_returns_user_with_bearer_token() -> None:
    config = _make_config()
    token, _ = create_access_token("admin", config)
    client = TestClient(_build_app(config))

    resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json() == {"username": "admin", "authenticated": True}


def test_me_returns_anonymous_when_auth_disabled() -> None:
    client = TestClient(_build_app(None))
    resp = client.get("/api/auth/me")
    assert resp.status_code == 200
    assert resp.json() == {"username": "anonymous", "authenticated": False}


def test_prod_missing_auth_jwt_secret_fails() -> None:
    with pytest.raises(RuntimeError):
        require_auth_config_for_environment({"APP_ENV": "production"})


def test_test_mode_missing_auth_jwt_secret_allows_disabled_auth() -> None:
    assert AuthConfig.from_mapping({"APP_ENV": "test"}) is None


def test_anonymous_fallback_impossible_in_prod() -> None:
    app = _build_app(None)
    app.state.runtime_config = {"APP_ENV": "production"}
    client = TestClient(app)

    resp = client.get("/api/protected")

    assert resp.status_code == 500
    assert "Authentication is required" in resp.json()["detail"]


# ---------------------------------------------------------------------------
#  Cookie-based auth
# ---------------------------------------------------------------------------


def test_cookie_is_accepted_by_protected_route() -> None:
    config = _make_config()
    client = TestClient(_build_app(config))

    # Login flow sets the cookie on the client automatically.
    r_login = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "s3cret-pass"},
    )
    assert r_login.status_code == 200

    # Subsequent request re-uses the cookie (no Authorization header).
    resp = client.get("/api/protected")
    assert resp.status_code == 200
    assert resp.json() == {"user": "admin"}


def test_protected_route_without_token_returns_401() -> None:
    config = _make_config()
    client = TestClient(_build_app(config))
    resp = client.get("/api/protected")
    assert resp.status_code == 401


def test_tampered_token_returns_401() -> None:
    config = _make_config()
    token, _ = create_access_token("admin", config)
    tampered = token[:-4] + "XXXX"
    client = TestClient(_build_app(config))
    resp = client.get(
        "/api/protected",
        headers={"Authorization": f"Bearer {tampered}"},
    )
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
#  Logout
# ---------------------------------------------------------------------------


def test_logout_clears_cookie() -> None:
    config = _make_config()
    client = TestClient(_build_app(config))

    client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "s3cret-pass"},
    )
    assert COOKIE_NAME in client.cookies

    token, _ = create_access_token("admin", config)
    resp = client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 204
    # The ``Set-Cookie`` clearing header is present with an empty / expired value.
    set_cookie = resp.headers.get("set-cookie", "")
    assert COOKIE_NAME in set_cookie
