from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.r02_elevenlabs_twilio_import_schema_resolver import (
    APPROVAL_PHRASE,
    build_official_twilio_import_payload,
    resolve_official_import_schema,
    run_import_schema_retry,
)
from tools.r02_elevenlabs_twilio_number_agent_sync import R02ProviderSyncHttpError
from tests.unit.test_r02_elevenlabs_twilio_number_agent_sync import FakeElevenLabsClient, FakeTwilioClient


def _twilio_co_phone() -> str:
    return "+" + "57" + "3001112233"


def _credential(label: str) -> str:
    return "TEST_ONLY_" + label.upper()


def test_official_twilio_import_schema_uses_sid_and_token() -> None:
    schema = resolve_official_import_schema()
    assert schema.confidence == "high"
    assert schema.required_fields == ("phone_number", "label", "sid", "token")


def test_import_payload_uses_official_schema_names(tmp_path: Path) -> None:
    twilio = FakeTwilioClient()
    eleven = FakeElevenLabsClient()
    state = {
        "twilio_numbers": [],
        "elevenlabs_numbers": [],
        "elevenlabs_agents": [],
    }
    from tools.r02_elevenlabs_twilio_number_agent_sync import collect_read_only_state, decide_sync

    state = collect_read_only_state(
        twilio_account_sid="AC" + ("1" * 32),
        twilio_auth_token=_credential("twilio_token"),
        elevenlabs_api_key=_credential("elevenlabs_key"),
        twilio_client=twilio,
        elevenlabs_client=eleven,
    )
    decision = decide_sync(state)
    payload = build_official_twilio_import_payload(
        decision,
        twilio_account_sid="AC" + ("1" * 32),
        twilio_auth_token=_credential("twilio_token"),
    )
    assert payload["provider"] == "twilio"
    assert payload["sid"].startswith("AC")
    assert payload["token"].startswith("TEST_ONLY")
    assert "twilio_account_sid" not in payload
    assert "twilio_auth_token" not in payload
    assert payload["supports_outbound"] is False


def test_no_approval_does_not_post_or_patch(tmp_path: Path) -> None:
    twilio = FakeTwilioClient()
    eleven = FakeElevenLabsClient()
    result = run_import_schema_retry(
        twilio_account_sid="AC" + ("2" * 32),
        twilio_auth_token=_credential("twilio_token"),
        elevenlabs_api_key=_credential("elevenlabs_key"),
        approval_phrase="NOPE",
        twilio_client=twilio,
        elevenlabs_client=eleven,
        private_root=tmp_path / ".local" / "r02-provider-sync",
        sanitized_output=tmp_path / ".local" / "r02-provider-sync" / "result.sanitized.json",
    )

    assert result["approval_gate_received"] is False
    assert result["import_retry_attempted"] is False
    assert all(call[0] == "GET" for call in eleven.calls)
    assert result["safety"]["new_calls_attempted"] is False


def test_import_retry_success_and_binding_are_sanitized(tmp_path: Path) -> None:
    twilio = FakeTwilioClient()
    eleven = FakeElevenLabsClient(assigned=False)
    twilio_token = _credential("twilio_token")
    eleven_key = _credential("elevenlabs_key")

    result = run_import_schema_retry(
        twilio_account_sid="AC" + ("3" * 32),
        twilio_auth_token=twilio_token,
        elevenlabs_api_key=eleven_key,
        approval_phrase=APPROVAL_PHRASE,
        twilio_client=twilio,
        elevenlabs_client=eleven,
        private_root=tmp_path / ".local" / "r02-provider-sync",
        sanitized_output=tmp_path / ".local" / "r02-provider-sync" / "result.sanitized.json",
    )
    text = json.dumps(result)

    assert result["import_schema_resolved"] is True
    assert result["import_retry_attempted"] is True
    assert result["import_retry_result"] == "success"
    assert result["phone_number_binding_result"] == "skipped_binding_already_correct"
    assert result["phone_number_binding_verified"] is True
    assert _twilio_co_phone() not in text
    assert twilio_token not in text
    assert eleven_key not in text
    assert result["safety"]["twilio_mutation_executed"] is False


class DuplicateElevenLabsClient(FakeElevenLabsClient):
    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any] | None = None) -> Any:
        if method.upper() == "POST" and path == "/convai/phone-numbers":
            self.phone = _twilio_co_phone()
            raise R02ProviderSyncHttpError(409, "conflict", "{\"detail\":\"already exists\"}")
        return super().request_json(method, path, api_key, payload)


def test_duplicate_import_is_handled_by_get_then_binding(tmp_path: Path) -> None:
    twilio = FakeTwilioClient()
    eleven = DuplicateElevenLabsClient(assigned=False)
    result = run_import_schema_retry(
        twilio_account_sid="AC" + ("4" * 32),
        twilio_auth_token=_credential("twilio_token"),
        elevenlabs_api_key=_credential("elevenlabs_key"),
        approval_phrase=APPROVAL_PHRASE,
        twilio_client=twilio,
        elevenlabs_client=eleven,
        private_root=tmp_path / ".local" / "r02-provider-sync",
        sanitized_output=tmp_path / ".local" / "r02-provider-sync" / "result.sanitized.json",
    )

    assert result["import_retry_result"] == "duplicate_or_already_exists"
    assert result["duplicate_already_exists_handled"] is True
    assert result["imported_phone_visible_after_retry"] is True
    assert result["phone_number_binding_result"] == "success"
