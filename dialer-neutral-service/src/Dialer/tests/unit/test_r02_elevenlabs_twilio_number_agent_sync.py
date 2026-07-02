from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tools.r02_elevenlabs_twilio_number_agent_sync import (
    APPROVAL_PHRASE,
    R02_AGENT_NAME,
    R02ProviderSyncPolicyError,
    build_twilio_import_payload,
    run_r02_sync,
    validate_elevenlabs_request,
    validate_twilio_request,
)


class FakeTwilioClient:
    def __init__(self, phone: str | None = None) -> None:
        self.phone = phone or _twilio_co_phone()
        self.calls: list[tuple[str, str, str]] = []

    def get_json(self, path: str, account_sid: str, auth_token: str) -> Any:
        self.calls.append((path, account_sid, auth_token))
        if path.endswith(".json") and "IncomingPhoneNumbers" not in path:
            return {"status": "active"}
        return {
            "incoming_phone_numbers": [
                {
                    "phone_number": self.phone,
                    "sid": "PN" + ("1" * 32),
                    "friendly_name": "CEDCO Colombia",
                    "iso_country": "CO",
                    "voice_url": "https://api.us.elevenlabs.io/twilio/inbound_call",
                    "voice_method": "POST",
                    "status_callback": "",
                    "capabilities": {"voice": True, "sms": False, "mms": False},
                    "messaging_service_sid": None,
                    "address_sid": "AD" + ("2" * 32),
                    "bundle_sid": "BU" + ("3" * 32),
                    "emergency_status": None,
                    "trunk_sid": None,
                    "application_sid": None,
                    "date_created": "2026-06-01T00:00:00Z",
                }
            ]
        }


class FakeElevenLabsClient:
    def __init__(self, phone: str | None = None, assigned: bool = True) -> None:
        self.agent_id = "agent_" + ("A" * 16)
        self.phone_id = "phnum_" + ("B" * 16)
        self.phone = phone or _el_different_co_phone()
        self.assigned = assigned
        self.agent_name = "CEDCO D02 Staging Agent"
        self.agent_config: dict[str, Any] = {"agent_id": self.agent_id, "name": self.agent_name}
        self.calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any] | None = None) -> Any:
        self.calls.append((method.upper(), path, payload))
        if path == "/user":
            return {"ok": True}
        if path == "/convai/agents":
            return {"agents": [{"agent_id": self.agent_id, "name": self.agent_name}]}
        if path == "/convai/phone-numbers":
            if method.upper() == "POST":
                self.phone = str(payload["phone_number"])
                self.assigned = bool(payload.get("agent_id"))
                return {"phone_number_id": self.phone_id, "phone_number": self.phone, "agent_id": payload.get("agent_id")}
            return {"phone_numbers": [self._phone_record()]}
        if path == f"/convai/agents/{self.agent_id}":
            return self.agent_config
        if path == f"/convai/agents/{self.agent_id}?enable_versioning_if_not_enabled=true":
            assert payload is not None
            self.agent_name = payload["name"]
            self.agent_config = {
                "agent_id": self.agent_id,
                "name": payload["name"],
                "conversation_config": payload["conversation_config"],
            }
            return self.agent_config
        if path == f"/convai/phone-numbers/{self.phone_id}":
            if method.upper() == "PATCH":
                self.assigned = True
                return self._phone_record()
            return self._phone_record()
        raise AssertionError(f"unexpected call {method} {path}")

    def _phone_record(self) -> dict[str, Any]:
        record: dict[str, Any] = {
            "phone_number": self.phone,
            "phone_number_id": self.phone_id,
            "provider": "twilio",
            "label": "CEDCO R02",
        }
        if self.assigned:
            record["assigned_agent"] = {"agent_id": self.agent_id, "name": self.agent_name}
        return record


def _twilio_co_phone() -> str:
    return "+" + "57" + "3001112233"


def _el_different_co_phone() -> str:
    return "+" + "57" + "3009998877"


def _credential(label: str) -> str:
    return "TEST_ONLY_" + label.upper()


def test_validate_blocks_call_and_transcript_paths() -> None:
    with pytest.raises(R02ProviderSyncPolicyError):
        validate_twilio_request("GET", "/2010-04-01/Accounts/ACx/Calls.json")
    with pytest.raises(R02ProviderSyncPolicyError):
        validate_elevenlabs_request("POST", "/convai/sip-trunk/outbound-call")
    with pytest.raises(R02ProviderSyncPolicyError):
        validate_elevenlabs_request("GET", "/convai/conversations/transcripts")


def test_no_approval_writes_no_go_without_mutations(tmp_path: Path) -> None:
    twilio = FakeTwilioClient()
    eleven = FakeElevenLabsClient()
    twilio_token = _credential("twilio_token")
    eleven_key = _credential("elevenlabs_key")

    result = run_r02_sync(
        twilio_account_sid="AC" + ("1" * 32),
        twilio_auth_token=twilio_token,
        elevenlabs_api_key=eleven_key,
        approval_phrase="NOPE",
        twilio_client=twilio,
        elevenlabs_client=eleven,
        private_root=tmp_path / ".local" / "r02-provider-sync",
        sanitized_output=tmp_path / ".local" / "r02-provider-sync" / "result.sanitized.json",
    )

    assert result["approval_gate_received"] is False
    assert result["import_attempted"] is False
    assert result["agent_update_attempted"] is False
    assert all(call[0] == "GET" for call in eleven.calls)
    assert result["safety"]["new_calls_attempted"] is False


def test_import_update_and_bind_with_different_elevenlabs_colombia_number(tmp_path: Path) -> None:
    twilio = FakeTwilioClient()
    eleven = FakeElevenLabsClient(phone=_el_different_co_phone(), assigned=True)
    twilio_token = _credential("twilio_token")
    eleven_key = _credential("elevenlabs_key")

    result = run_r02_sync(
        twilio_account_sid="AC" + ("2" * 32),
        twilio_auth_token=twilio_token,
        elevenlabs_api_key=eleven_key,
        approval_phrase=APPROVAL_PHRASE,
        twilio_client=twilio,
        elevenlabs_client=eleven,
        private_root=tmp_path / ".local" / "r02-provider-sync",
        sanitized_output=tmp_path / ".local" / "r02-provider-sync" / "result.sanitized.json",
    )
    text = json.dumps(result)

    assert result["exact_private_number_comparison_result"] == "DIFFERENT_NUMBER_IN_ELEVENLABS"
    assert result["import_attempted"] is True
    assert result["import_result"] == "success"
    assert result["agent_update_result"] == "success"
    assert result["agent_renamed_to_r02"] is True
    assert result["spanish_first_message_configured"] is True
    assert result["phone_binding_result"] == "success"
    assert result["phone_number_reassigned"] is True
    assert _twilio_co_phone() not in text
    assert twilio_token not in text
    assert eleven_key not in text
    assert result["safety"]["twilio_mutation_executed"] is False
    assert result["safety"]["outbound_call_called"] is False


def test_same_number_skips_import_and_keeps_binding(tmp_path: Path) -> None:
    twilio = FakeTwilioClient()
    eleven = FakeElevenLabsClient(phone=_twilio_co_phone(), assigned=True)
    twilio_token = _credential("twilio_token")
    eleven_key = _credential("elevenlabs_key")

    result = run_r02_sync(
        twilio_account_sid="AC" + ("3" * 32),
        twilio_auth_token=twilio_token,
        elevenlabs_api_key=eleven_key,
        approval_phrase=APPROVAL_PHRASE,
        twilio_client=twilio,
        elevenlabs_client=eleven,
        private_root=tmp_path / ".local" / "r02-provider-sync",
        sanitized_output=tmp_path / ".local" / "r02-provider-sync" / "result.sanitized.json",
    )

    assert result["exact_private_number_comparison_result"] == "SAME_NUMBER_ALREADY_IN_ELEVENLABS"
    assert result["import_attempted"] is False
    assert result["import_skipped_reason"] == "import_not_needed_same_number_already_visible"
    assert result["phone_binding_result"] == "skipped_binding_already_correct"
    assert all(call[0] != "POST" for call in eleven.calls)


def test_twilio_import_payload_contains_private_fields_only_before_sanitization() -> None:
    candidate = FakeTwilioClient().get_json(
        "/2010-04-01/Accounts/AC" + ("4" * 32) + "/IncomingPhoneNumbers.json",
        "AC" + ("4" * 32),
        "TOKEN",
    )
    from tools.twilio_elevenlabs_r02_readonly_inventory import extract_twilio_numbers

    phone = extract_twilio_numbers(candidate)[0]
    twilio_token = _credential("twilio_token")
    payload = build_twilio_import_payload(
        phone,
        twilio_account_sid="AC" + ("5" * 32),
        twilio_auth_token=twilio_token,
        agent_id="agent_" + ("Z" * 16),
    )

    assert payload["provider"] == "twilio"
    assert payload["phone_number"] == _twilio_co_phone()
    assert payload["twilio_account_sid"].startswith("AC")
    assert payload["twilio_auth_token"] == twilio_token
    assert payload["agent_id"].startswith("agent_")
