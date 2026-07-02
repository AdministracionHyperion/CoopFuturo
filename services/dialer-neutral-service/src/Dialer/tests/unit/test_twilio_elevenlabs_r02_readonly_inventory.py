from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import pytest

from tools.twilio_elevenlabs_r02_readonly_inventory import (
    ProviderHttpError,
    ProviderInventoryError,
    UrllibTwilioReadonlyClient,
    assert_no_sanitized_leaks,
    classify_twilio_billing_status,
    classify_twilio_number,
    country_region_hint,
    redact_string,
    reconcile,
    run_inventory,
    validate_readonly_path,
)


class FakeTwilioClient:
    def __init__(self, responses: dict[str, Any]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, str, str]] = []

    def get_json(self, path: str, account_sid: str, auth_token: str) -> Any:
        self.calls.append((path, account_sid, auth_token))
        if "error" in self.responses:
            raise self.responses["error"]
        if path.endswith(".json"):
            return self.responses["account"]
        return self.responses["incoming_phone_numbers"]


class FakeElevenLabsClient:
    def __init__(self, responses: dict[str, Any]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, str]] = []

    def get_json(self, path: str, api_key: str) -> Any:
        self.calls.append((path, api_key))
        return self.responses.get(path, {})


def _co_phone() -> str:
    return "+" + "57" + "3001112233"


def _us_phone() -> str:
    return "+" + "1" + "5551234567"


def _credential(label: str) -> str:
    return "TEST_ONLY_" + label.upper()


def _twilio_payload(phone: str | None = None) -> dict[str, Any]:
    phone = phone or _co_phone()
    return {
        "incoming_phone_numbers": [
            {
                "phone_number": phone,
                "sid": "PN" + ("a" * 32),
                "friendly_name": "CEDCO R02 Demo",
                "iso_country": "CO",
                "voice_url": "https://api.us.elevenlabs.io/twilio/inbound_call",
                "voice_method": "POST",
                "status_callback": "",
                "capabilities": {"voice": True, "sms": True, "mms": False},
                "messaging_service_sid": None,
                "address_sid": "AD" + ("b" * 32),
                "bundle_sid": "BU" + ("c" * 32),
                "emergency_status": None,
                "trunk_sid": None,
                "application_sid": None,
                "date_created": "2026-06-01T00:00:00Z",
            }
        ]
    }


def _elevenlabs_payload(phone: str | None = None) -> dict[str, Any]:
    phone = phone or _co_phone()
    agent_id = "agent_" + ("A" * 16)
    phone_id = "phnum_" + ("B" * 16)
    return {
        "/user": {"name": "workspace"},
        "/user/subscription": {"tier": "test"},
        "/convai/agents": {"agents": [{"agent_id": agent_id, "name": "CEDCO R02 Test Agent"}]},
        "/convai/phone-numbers": {
            "phone_numbers": [
                {
                    "phone_number": phone,
                    "phone_number_id": phone_id,
                    "provider": "twilio",
                    "label": "cedco demo",
                    "assigned_agent": {"agent_id": agent_id, "name": "CEDCO R02 Test Agent"},
                }
            ]
        },
    }


def test_rejects_non_get_and_mutation_paths() -> None:
    with pytest.raises(ProviderInventoryError):
        validate_readonly_path("twilio", "POST", "/2010-04-01/Accounts/ACx/IncomingPhoneNumbers.json")
    with pytest.raises(ProviderInventoryError):
        validate_readonly_path("elevenlabs", "GET", "/convai/sip-trunk/outbound-call")
    with pytest.raises(ProviderInventoryError):
        validate_readonly_path("twilio", "GET", "/2010-04-01/Accounts/ACx/Calls.json")


def test_run_inventory_reconciles_existing_colombia_number_without_leaks(tmp_path: Path) -> None:
    twilio_sid = "AC" + ("1" * 32)
    twilio_credential = _credential("twilio")
    elevenlabs_credential = _credential("elevenlabs")
    output = tmp_path / "inventory.sanitized.json"
    result = run_inventory(
        twilio_account_sid=twilio_sid,
        twilio_auth_token=twilio_credential,
        elevenlabs_api_key=elevenlabs_credential,
        twilio_client=FakeTwilioClient({"account": {"status": "active"}, "incoming_phone_numbers": _twilio_payload()}),
        elevenlabs_client=FakeElevenLabsClient(_elevenlabs_payload()),
        sanitized_output=output,
    )
    text = json.dumps(result) + output.read_text(encoding="utf-8")

    assert result["http_methods_used"] == ["GET"]
    assert result["twilio"]["credential_mode"] == "AUTH_TOKEN_ONLY"
    assert result["twilio"]["api_key_auth_supported"] is False
    assert result["twilio"]["account_status"] == "active"
    assert result["twilio"]["account_suspension_billing_status"] == "TWILIO_ACCOUNT_ACTIVE"
    assert result["twilio"]["numbers_count"] == 1
    assert result["elevenlabs"]["agents_count"] == 1
    assert result["elevenlabs"]["phone_numbers_count"] == 1
    assert result["reconciliation"]["result"] == "SAFE_TO_REUSE_EXISTING_TWILIO_NUMBER_FOR_CEDCO_AFTER_AGENT_CONFIG"
    assert result["safety"]["twilio_mutation_executed"] is False
    assert result["safety"]["elevenlabs_mutation_executed"] is False
    assert _co_phone() not in text
    assert twilio_sid not in text
    assert twilio_credential not in text
    assert elevenlabs_credential not in text
    assert "agent_" + ("A" * 16) not in text
    assert "phnum_" + ("B" * 16) not in text


def test_reconciliation_needs_twilio_config_when_voice_webhook_differs() -> None:
    payload = _twilio_payload()
    payload["incoming_phone_numbers"][0]["voice_url"] = "https://example.invalid/voice"
    result = run_inventory(
        twilio_account_sid="AC" + ("2" * 32),
        twilio_auth_token=_credential("twilio"),
        elevenlabs_api_key=_credential("elevenlabs"),
        twilio_client=FakeTwilioClient({"account": {"status": "active"}, "incoming_phone_numbers": payload}),
        elevenlabs_client=FakeElevenLabsClient(_elevenlabs_payload()),
    )

    assert result["reconciliation"]["result"] == "NEED_TWILIO_CONFIG_CHANGE"


def test_elevenlabs_inbound_webhook_host_alias_is_accepted() -> None:
    from tools.twilio_elevenlabs_r02_readonly_inventory import voice_webhook_points_to_elevenlabs

    assert voice_webhook_points_to_elevenlabs("https://api.elevenlabs.io/twilio/inbound_call")


def test_twilio_auth_failure_keeps_number_count_unknown() -> None:
    result = run_inventory(
        twilio_account_sid="AC" + ("9" * 32),
        twilio_auth_token=_credential("twilio"),
        elevenlabs_api_key=_credential("elevenlabs"),
        twilio_client=FakeTwilioClient({"error": ProviderHttpError(401, "auth_failed")}),
        elevenlabs_client=FakeElevenLabsClient(_elevenlabs_payload()),
    )

    assert result["twilio"]["account_auth_status"] == "auth_failed"
    assert result["twilio"]["account_suspension_billing_status"] == "TWILIO_AUTH_FAILED"
    assert result["twilio"]["incoming_phone_numbers_status"] == "auth_failed"
    assert result["twilio"]["numbers_count"] == "unknown"
    assert result["twilio"]["numbers_count_known"] is False


def test_reconciliation_needs_phone_binding_when_elevenlabs_number_missing() -> None:
    result = run_inventory(
        twilio_account_sid="AC" + ("3" * 32),
        twilio_auth_token=_credential("twilio"),
        elevenlabs_api_key=_credential("elevenlabs"),
        twilio_client=FakeTwilioClient({"account": {"status": "active"}, "incoming_phone_numbers": _twilio_payload()}),
        elevenlabs_client=FakeElevenLabsClient({"/user": {}, "/convai/agents": {"agents": []}, "/convai/phone-numbers": {"phone_numbers": []}}),
    )

    assert result["reconciliation"]["result"] == "NEED_PHONE_NUMBER_IMPORT_IN_ELEVENLABS"


def test_reconciliation_needs_import_when_elevenlabs_has_different_colombia_number() -> None:
    different_number = "+" + "57" + "3009998877"
    result = run_inventory(
        twilio_account_sid="AC" + ("6" * 32),
        twilio_auth_token=_credential("twilio"),
        elevenlabs_api_key=_credential("elevenlabs"),
        twilio_client=FakeTwilioClient({"account": {"status": "active"}, "incoming_phone_numbers": _twilio_payload()}),
        elevenlabs_client=FakeElevenLabsClient(_elevenlabs_payload(different_number)),
    )

    assert result["reconciliation"]["elevenlabs_colombia_number_visible"] is True
    assert result["reconciliation"]["same_number_seen_in_twilio_and_elevenlabs"] is False
    assert result["reconciliation"]["result"] == "NEED_PHONE_NUMBER_IMPORT_IN_ELEVENLABS"


def test_legacy_friendly_name_is_do_not_use() -> None:
    payload = _twilio_payload()
    payload["incoming_phone_numbers"][0]["friendly_name"] = "NextVoice legacy"
    result = run_inventory(
        twilio_account_sid="AC" + ("4" * 32),
        twilio_auth_token=_credential("twilio"),
        elevenlabs_api_key=_credential("elevenlabs"),
        twilio_client=FakeTwilioClient({"account": {"status": "active"}, "incoming_phone_numbers": payload}),
        elevenlabs_client=FakeElevenLabsClient(_elevenlabs_payload()),
    )

    assert result["reconciliation"]["result"] == "DO_NOT_USE_LEGACY_NUMBER"


def test_redaction_helpers_do_not_expose_provider_values() -> None:
    text = _co_phone() + " (754) 802-2068 576013285121 AC" + ("5" * 32) + " agent_" + ("C" * 16) + " phnum_" + ("D" * 16)

    redacted = redact_string(text)

    assert _co_phone() not in redacted
    assert "(754) 802-2068" not in redacted
    assert "576013285121" not in redacted
    assert "AC" + ("5" * 32) not in redacted
    assert "agent_" not in redacted
    assert "phnum_" not in redacted


def test_country_region_hint() -> None:
    assert country_region_hint(_co_phone(), None) == "country_code_57"
    assert country_region_hint(None, "CO") == "country_code_57"
    assert country_region_hint(_us_phone(), None) == "country_code_1"


def test_classify_twilio_billing_status() -> None:
    assert classify_twilio_billing_status("active", "ok") == "TWILIO_ACCOUNT_ACTIVE"
    assert classify_twilio_billing_status("suspended", "ok") == "TWILIO_ACCOUNT_STILL_SUSPENDED"
    assert classify_twilio_billing_status(None, "auth_failed") == "TWILIO_AUTH_FAILED"
    assert classify_twilio_billing_status(None, "endpoint_not_found") == "TWILIO_BILLING_STATUS_UNKNOWN"


def test_assert_no_sanitized_leaks_blocks_raw_values() -> None:
    with pytest.raises(ProviderInventoryError):
        assert_no_sanitized_leaks({"phone": _co_phone()})


def test_twilio_client_strips_credentials_before_basic_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, str] = {}

    class Response:
        def __enter__(self) -> "Response":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def read(self) -> bytes:
            return b"{}"

    def fake_urlopen(request: Any, timeout: int) -> Response:
        captured["authorization"] = request.headers["Authorization"]
        captured["timeout"] = str(timeout)
        return Response()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = UrllibTwilioReadonlyClient()

    client.get_json("/2010-04-01/Accounts/" + "AC" + ("1" * 32) + ".json", " AC" + ("1" * 32) + " ", " token-with-space ")

    encoded = captured["authorization"].removeprefix("Basic ")
    decoded = base64.b64decode(encoded).decode("utf-8")
    assert decoded == "AC" + ("1" * 32) + ":token-with-space"
