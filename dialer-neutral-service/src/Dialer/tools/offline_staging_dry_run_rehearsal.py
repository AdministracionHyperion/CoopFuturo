"""Offline staging dry-run rehearsal for internal Hyperion endpoints.

The rehearsal uses FastAPI's in-process TestClient. It does not open a live
server, call a URL, connect to a database, or touch a provider.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from adapters.primary.api.routes.internal_hyperion import (
    reset_internal_hyperion_idempotency_for_tests,
    router as internal_router,
)


ROOT = Path(__file__).resolve().parents[3]
DRY_RUN_TEMPLATE = ROOT / "config" / "staging-templates" / "dry-run.safe-request.example.json"

SAFE_RUNTIME_CONFIG = {
    "DIALER_RUNTIME_ENV": "sandbox",
    "DIALER_INTERNAL_ENDPOINTS_MODE": "dry-run-only",
    "DIALER_LIVE_DISPATCH_ENABLED": "false",
    "DIALER_PROVIDER_EGRESS_ENABLED": "false",
    "IDEMPOTENCY_STORE_MODE": "memory",
    "IDEMPOTENCY_MIGRATION_STATUS": "not_applied",
}

SENSITIVE_OUTPUT_MARKERS = (
    "AUTH_JWT_SECRET",
    "ELEVENLABS_API_KEY",
    "DEMO_API_KEY",
    "SIP_PASSWORD",
    "DB_PASSWORD",
    "GOOGLE_CLOUD_PRIVATE_KEY",
    "DATABASE_URL",
    "-----BEGIN",
    "phone_number_id",
    "agent_id",
    "phnum_",
    "+57",
    "rawTranscript",
    "rawPayload",
    "audioUrl",
    "transcript",
)


@dataclass(frozen=True)
class OfflineRehearsalResult:
    readiness: dict[str, Any]
    dry_run: dict[str, Any]
    replay: dict[str, Any]
    conflict_status_code: int
    dispatch: dict[str, Any]
    network_used: bool = False
    provider_used: bool = False
    db_used: bool = False

    def safe_summary(self) -> str:
        return "\n".join(
            [
                "OFFLINE_STAGING_DRY_RUN_REHEARSAL_PASSED",
                (
                    "readiness: "
                    f"dry_run_ready={_bool_text(self.readiness['dry_run_ready'])} "
                    f"dispatch_ready={_bool_text(self.readiness['dispatch_ready'])} "
                    "dispatch_blocked_reason=live_dispatch_disabled "
                    f"provider_egress_enabled={_bool_text(self.readiness['provider_egress_enabled'])} "
                    f"live_dispatch_enabled={_bool_text(self.readiness['live_dispatch_enabled'])}"
                ),
                (
                    "dry_run: "
                    f"status={self.dry_run['status']} "
                    f"provider_egress={_bool_text(self.dry_run['provider_egress'])} "
                    f"would_call_provider={_bool_text(self.dry_run['would_call_provider'])}"
                ),
                f"replay: equivalent={_bool_text(self.replay == self.dry_run)}",
                f"conflict: status_code={self.conflict_status_code}",
                (
                    "dispatch: "
                    f"status={self.dispatch['status']} "
                    f"reason={self.dispatch['reason']} "
                    f"provider_egress={_bool_text(self.dispatch['provider_egress'])} "
                    f"would_call_provider={_bool_text(self.dispatch['would_call_provider'])}"
                ),
                f"network_used={_bool_text(self.network_used)}",
                f"provider_used={_bool_text(self.provider_used)}",
                f"db_used={_bool_text(self.db_used)}",
            ]
        )


def build_offline_test_app() -> FastAPI:
    reset_internal_hyperion_idempotency_for_tests()
    app = FastAPI()
    app.state.runtime_config = dict(SAFE_RUNTIME_CONFIG)
    app.include_router(internal_router)
    return app


def load_safe_dry_run_payload() -> dict[str, Any]:
    return json.loads(DRY_RUN_TEMPLATE.read_text(encoding="utf-8"))


def run_offline_staging_dry_run_rehearsal() -> OfflineRehearsalResult:
    app = build_offline_test_app()
    client = TestClient(app)
    payload = load_safe_dry_run_payload()
    key = str(payload["idempotency_key"])

    readiness_response = client.get("/internal/hyperion/readiness")
    _assert_status(readiness_response.status_code, 200, "readiness")
    readiness = readiness_response.json()
    _assert_readiness(readiness)

    dry_run_response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    _assert_status(dry_run_response.status_code, 202, "dry-run")
    dry_run = dry_run_response.json()
    _assert_dry_run(dry_run)

    replay_payload = dict(reversed(list(payload.items())))
    replay_response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=replay_payload,
        headers={"Idempotency-Key": key},
    )
    _assert_status(replay_response.status_code, 202, "dry-run replay")
    replay = replay_response.json()
    if replay != dry_run:
        raise AssertionError("dry-run replay did not return an equivalent response")

    conflict_payload = copy.deepcopy(payload)
    conflict_payload["safe_contact_ref"] = "contact_ref_sandbox_002"
    conflict_response = client.post(
        "/internal/hyperion/calls/dry-run",
        json=conflict_payload,
        headers={"Idempotency-Key": key},
    )
    _assert_status(conflict_response.status_code, 409, "dry-run conflict")

    dispatch_key = "hyperion-sandbox-dispatch-key-001"
    dispatch_payload = copy.deepcopy(payload)
    dispatch_payload["idempotency_key"] = dispatch_key
    dispatch_response = client.post(
        "/internal/hyperion/calls/dispatch",
        json=dispatch_payload,
        headers={"Idempotency-Key": dispatch_key},
    )
    _assert_status(dispatch_response.status_code, 403, "dispatch")
    dispatch = dispatch_response.json()
    _assert_dispatch(dispatch)

    result = OfflineRehearsalResult(
        readiness=readiness,
        dry_run=dry_run,
        replay=replay,
        conflict_status_code=conflict_response.status_code,
        dispatch=dispatch,
    )
    _assert_safe_output(result.safe_summary())
    return result


def main() -> int:
    try:
        result = run_offline_staging_dry_run_rehearsal()
    except Exception as exc:  # noqa: BLE001
        print("OFFLINE_STAGING_DRY_RUN_REHEARSAL_FAILED")
        print(_safe_failure_message(exc))
        return 1
    print(result.safe_summary())
    return 0


def _assert_readiness(body: dict[str, Any]) -> None:
    if body.get("dry_run_ready") is not True:
        raise AssertionError("readiness did not report dry_run_ready=true")
    if body.get("dispatch_ready") is not False:
        raise AssertionError("readiness did not keep dispatch_ready=false")
    if body.get("provider_egress_enabled") is not False:
        raise AssertionError("readiness did not keep provider egress disabled")
    if body.get("live_dispatch_enabled") is not False:
        raise AssertionError("readiness did not keep live dispatch disabled")
    if "live_dispatch_disabled" not in body.get("dispatch_blocked_reason", []):
        raise AssertionError("readiness missing live_dispatch_disabled blocker")
    _assert_safe_output(json.dumps(body, sort_keys=True))


def _assert_dry_run(body: dict[str, Any]) -> None:
    if body.get("status") != "dry_run_accepted":
        raise AssertionError("dry-run did not return dry_run_accepted")
    if body.get("provider_egress") is not False:
        raise AssertionError("dry-run reported provider egress")
    if body.get("would_call_provider") is not False:
        raise AssertionError("dry-run reported a future provider call")
    _assert_safe_output(json.dumps(body, sort_keys=True))


def _assert_dispatch(body: dict[str, Any]) -> None:
    if body.get("status") != "blocked":
        raise AssertionError("dispatch did not return blocked")
    if body.get("reason") != "live_dispatch_disabled":
        raise AssertionError("dispatch did not report live_dispatch_disabled")
    if body.get("provider_egress") is not False:
        raise AssertionError("dispatch reported provider egress")
    if body.get("would_call_provider") is not False:
        raise AssertionError("dispatch reported a future provider call")
    _assert_safe_output(json.dumps(body, sort_keys=True))


def _assert_status(actual: int, expected: int, step: str) -> None:
    if actual != expected:
        raise AssertionError(f"{step} returned status {actual}, expected {expected}")


def _assert_safe_output(text: str) -> None:
    lower_text = text.lower()
    if "phone" in lower_text:
        raise AssertionError("unsafe phone marker reached rehearsal output")
    for marker in SENSITIVE_OUTPUT_MARKERS:
        if marker.lower() in lower_text:
            raise AssertionError("unsafe sensitive marker reached rehearsal output")


def _safe_failure_message(exc: Exception) -> str:
    message = str(exc)
    if not message:
        return "validation failed"
    try:
        _assert_safe_output(message)
    except AssertionError:
        return "validation failed"
    return f"validation failed: {message}"


def _bool_text(value: bool) -> str:
    return "true" if value else "false"


if __name__ == "__main__":
    raise SystemExit(main())
