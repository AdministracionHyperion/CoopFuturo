from __future__ import annotations

import hashlib
import hmac
import json
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from adapters.primary.api.routes.webhooks import (
    router as webhooks_router,
    set_outcome_use_case,
)


def _client(runtime_config: dict) -> TestClient:
    app = FastAPI()
    app.state.runtime_config = runtime_config
    app.include_router(webhooks_router)
    return TestClient(app)


def _body() -> bytes:
    return json.dumps({"conversation_id": "conv_sanitized", "status": "completed"}).encode(
        "utf-8"
    )


def _signature(body: bytes, secret: str) -> str:
    ts = str(int(time.time()))
    digest = hmac.new(
        secret.encode("utf-8"),
        f"{ts}.{body.decode('utf-8')}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"t={ts},v0={digest}"


def test_prod_missing_webhook_secret_rejects() -> None:
    client = _client({"APP_ENV": "production"})

    response = client.post("/webhooks/call-completed", content=_body())

    assert response.status_code == 503


def test_prod_invalid_signature_rejects() -> None:
    client = _client(
        {
            "APP_ENV": "production",
            "ELEVENLABS_WEBHOOK_SECRET": "<REDACTED_WEBHOOK_SECRET>",
        }
    )

    response = client.post(
        "/webhooks/call-completed",
        content=_body(),
        headers={"ElevenLabs-Signature": "t=1,v0=bad"},
    )

    assert response.status_code == 401


def test_test_mode_without_secret_accepts_mock_webhook() -> None:
    client = _client({"APP_ENV": "test"})

    response = client.post("/webhooks/call-completed", content=_body())

    assert response.status_code == 202
    assert response.json()["status"] == "accepted"


def test_prod_valid_signature_accepts() -> None:
    secret = "<REDACTED_WEBHOOK_SECRET>"
    body = _body()
    client = _client({"APP_ENV": "production", "ELEVENLABS_WEBHOOK_SECRET": secret})

    response = client.post(
        "/webhooks/call-completed",
        content=body,
        headers={"ElevenLabs-Signature": _signature(body, secret)},
    )

    assert response.status_code == 202


def test_prod_missing_webhook_secret_rejects_status_webhook() -> None:
    client = _client({"APP_ENV": "production"})

    response = client.post("/webhooks/call-status", content=_body())

    assert response.status_code == 503


def test_prod_invalid_signature_rejects_status_webhook() -> None:
    client = _client(
        {
            "APP_ENV": "production",
            "ELEVENLABS_WEBHOOK_SECRET": "<REDACTED_WEBHOOK_SECRET>",
        }
    )

    response = client.post(
        "/webhooks/call-status",
        content=_body(),
        headers={"ElevenLabs-Signature": "t=1,v0=bad"},
    )

    assert response.status_code == 401


def test_test_mode_without_secret_accepts_mock_status_webhook() -> None:
    client = _client({"APP_ENV": "test"})

    response = client.post("/webhooks/call-status", content=_body())

    assert response.status_code == 200
    assert response.json()["message"] == "ok"


def test_prod_valid_signature_accepts_status_webhook() -> None:
    secret = "<REDACTED_WEBHOOK_SECRET>"
    body = _body()
    client = _client({"APP_ENV": "production", "ELEVENLABS_WEBHOOK_SECRET": secret})

    response = client.post(
        "/webhooks/call-status",
        content=body,
        headers={"ElevenLabs-Signature": _signature(body, secret)},
    )

    assert response.status_code == 200


def teardown_function() -> None:
    set_outcome_use_case(None)
