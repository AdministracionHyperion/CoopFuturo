from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from adapters.primary.api.schemas.hyperion_internal_schemas import (
    HyperionDispatchBlockedResponse,
    HyperionDryRunRequest,
    HyperionDryRunResponse,
    InternalEndpointReadinessResponse,
)
from core.domain.idempotency import IdempotencyKey


ROOT = Path(__file__).resolve().parents[4]
TEMPLATE_DIR = ROOT / "config" / "staging-templates"
ENV_TEMPLATE = TEMPLATE_DIR / "env.staging.example"


def _load_json(name: str) -> dict[str, Any]:
    return json.loads((TEMPLATE_DIR / name).read_text(encoding="utf-8"))


def _all_template_text() -> str:
    return "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(TEMPLATE_DIR.iterdir())
        if path.is_file()
    )


def test_env_staging_example_contains_only_empty_placeholders() -> None:
    allowed = {
        "DIALER_RUNTIME_ENV",
        "DIALER_INTERNAL_ENDPOINTS_MODE",
        "DIALER_LIVE_DISPATCH_ENABLED",
        "DIALER_PROVIDER_EGRESS_ENABLED",
        "IDEMPOTENCY_STORE_MODE",
        "IDEMPOTENCY_MIGRATION_STATUS",
        "DIALER_DB_CONFIG_REF",
        "AUTH_JWT_SECRET_REF",
        "ELEVENLABS_WEBHOOK_SECRET_REF",
    }
    seen: set[str] = set()

    for line in ENV_TEMPLATE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        name, value = stripped.split("=", 1)
        seen.add(name)
        assert name in allowed
        assert value == ""

    assert seen == allowed


def test_templates_do_not_contain_phone_or_provider_ids() -> None:
    text = _all_template_text()

    assert "phone" not in text.lower()
    assert "agent_id" not in text
    assert "phone_number_id" not in text
    assert "phnum_" not in text
    assert "+57" not in text


def test_templates_do_not_contain_provider_keys_or_secret_values() -> None:
    text = _all_template_text()

    assert "ELEVENLABS_API_KEY" not in text
    assert "DEMO_API_KEY" not in text
    assert "SIP_PASSWORD" not in text
    assert "DB_PASSWORD" not in text
    assert "GOOGLE_CLOUD_PRIVATE_KEY" not in text
    assert "DATABASE_URL" not in text
    assert "-----BEGIN" not in text


def test_dry_run_request_template_passes_internal_contract() -> None:
    payload = _load_json("dry-run.safe-request.example.json")

    parsed = HyperionDryRunRequest.model_validate(payload)

    assert parsed.consent.granted is True
    assert parsed.safe_contact_ref == "contact_ref_sandbox_001"
    assert parsed.idempotency_key == "hyperion-sandbox-key-001"
    assert IdempotencyKey.validate(parsed.idempotency_key) == parsed.idempotency_key


def test_dry_run_response_template_is_safe() -> None:
    response = HyperionDryRunResponse.model_validate(
        _load_json("dry-run.safe-response.example.json")
    )

    assert response.status == "dry_run_accepted"
    assert response.provider_egress is False
    assert response.would_call_provider is False


def test_blocked_dispatch_response_template_is_safe() -> None:
    response = HyperionDispatchBlockedResponse.model_validate(
        _load_json("dispatch.blocked-response.example.json")
    )

    assert response.reason == "live_dispatch_disabled"
    assert response.provider_egress is False
    assert response.would_call_provider is False


def test_readiness_expected_template_keeps_dispatch_blocked() -> None:
    response = InternalEndpointReadinessResponse.model_validate(
        _load_json("readiness.expected.json")
    )

    assert response.dry_run_ready is True
    assert response.dispatch_ready is False
    assert response.provider_egress_enabled is False
    assert response.live_dispatch_enabled is False
    assert "live_dispatch_disabled" in response.dispatch_blocked_reason
    assert "live_dispatch_disabled" in response.blockers


def test_templates_pass_dangerous_pattern_scanner() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "dangerous-pattern-scan.py"),
            str(TEMPLATE_DIR),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "DANGEROUS_PATTERN_SCAN_PASSED" in result.stdout
