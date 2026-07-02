from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tools.elevenlabs_no_call_provisioning import (
    AGENT_CREATE_PATH,
    AGENTS_LIST_PATH,
    PHONE_NUMBER_IMPORT_PATH,
    PHONE_NUMBERS_LIST_PATH,
    ProvisioningHttpError,
    ProvisioningPolicyError,
    build_agent_payload,
    build_phone_import_payload,
    ensure_private_output_dir,
    ensure_selected_ddi_path,
    load_selected_ddi,
    redact_string,
    run_no_call_provisioning,
    validate_provider_request,
)


class FakeNoCallClient:
    def __init__(self, responses: dict[tuple[str, str], Any] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[tuple[str, str, str, dict[str, Any] | None]] = []

    def request_json(
        self,
        method: str,
        path: str,
        api_key: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        self.calls.append((method, path, api_key, payload))
        value = self.responses.get((method, path), {})
        if isinstance(value, Exception):
            raise value
        return value


def fake_phone() -> str:
    return "+" + "".join(("1555", "123", "4567"))


def fake_agent_id(suffix: str = "B") -> str:
    return "agent" + "_" + (suffix * 12)


def fake_phone_id(suffix: str = "A") -> str:
    return "phnum" + "_" + (suffix * 12)


def fake_new_credential() -> str:
    return "TEST_ONLY" + "_NEW_CREDENTIAL"


def write_selected(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "selected_candidates": [
                    {
                        "phone_number": fake_phone(),
                        "phone_number_id": fake_phone_id(),
                        "provider": "sip_trunk",
                        "provider_config": {
                            "transport": "tls",
                            "media_encryption": "required",
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


def write_agent_private(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "api_key_stored": False,
                "agent_response": {
                    "agent_id": fake_agent_id(),
                },
            }
        ),
        encoding="utf-8",
    )


def test_validate_provider_request_blocks_outbound_delete_and_unknown_paths() -> None:
    with pytest.raises(ProvisioningPolicyError):
        validate_provider_request("POST", "/convai/sip-trunk/outbound-call")
    with pytest.raises(ProvisioningPolicyError):
        validate_provider_request("DELETE", "/convai/agents/agent_delete")
    with pytest.raises(ProvisioningPolicyError):
        validate_provider_request("POST", "/convai/agents/update")


def test_validate_provider_request_allows_only_expected_no_call_paths() -> None:
    validate_provider_request("POST", AGENT_CREATE_PATH)
    validate_provider_request("GET", AGENTS_LIST_PATH)
    validate_provider_request("GET", PHONE_NUMBERS_LIST_PATH)


def test_private_output_and_selected_paths_must_stay_under_local() -> None:
    with pytest.raises(ProvisioningPolicyError):
        ensure_private_output_dir(Path("provider-provisioning-private"))
    with pytest.raises(ProvisioningPolicyError):
        ensure_selected_ddi_path(Path("ddi-candidates/selected.private.json"))

    assert ensure_private_output_dir(Path(".local/provider-provisioning-private")).parts[:2] == (
        ".local",
        "provider-provisioning-private",
    )
    assert ensure_selected_ddi_path(Path(".local/ddi-candidates/selected-ddi-subset.private.json")).parts[:2] == (
        ".local",
        "ddi-candidates",
    )


def test_load_selected_ddi_requires_exactly_one_private_candidate() -> None:
    selected = Path(".local/ddi-candidates/test-selected-ddi.private.json")
    write_selected(selected)

    result = load_selected_ddi(selected)

    assert result["phone_number"] == fake_phone()
    assert result["provider"] == "sip_trunk"
    assert result["provider_config"]["transport"] == "tls"
    selected.unlink()


def test_agent_payload_is_minimal_no_call_staging_payload() -> None:
    payload = build_agent_payload("CEDCO D02 Staging Agent")

    assert payload["name"] == "CEDCO D02 Staging Agent"
    assert payload["conversation_config"] == {}
    assert payload["platform_settings"] == {}
    assert "no-call" in payload["tags"]


def test_phone_import_payload_matches_official_sip_schema() -> None:
    opaque_value = "value" + "_redacted"
    payload = build_phone_import_payload(
        phone_number=fake_phone(),
        sip_domain="sip" + ".example.invalid",
        sip_username="user_redacted",
        sip_password=opaque_value,
        label="CEDCO D02 Staging Selected DDI",
        agent_id=fake_agent_id(),
        sip_transport="tls",
        sip_media_encryption="required",
    )

    assert payload["provider"] == "sip_trunk"
    assert payload["phone_number"] == fake_phone()
    assert payload["agent_id"] == fake_agent_id()
    assert "sip_trunk" not in payload
    assert payload["outbound_trunk_config"] == {
        "address": "sip" + ".example.invalid",
        "transport": "tls",
        "media_encryption": "required",
        "credentials": {
            "username": "user_redacted",
            "password": opaque_value,
        },
    }


def test_run_no_call_provisioning_creates_agent_without_printing_key(
    capsys: pytest.CaptureFixture[str],
) -> None:
    credential = fake_new_credential()
    selected = Path(".local/ddi-candidates/test-selected-ddi.private.json")
    private_dir = Path(".local/provider-provisioning-private/test-agent")
    sanitized_output = private_dir / "summary.sanitized.json"
    write_selected(selected)
    client = FakeNoCallClient(
        {
            ("POST", AGENT_CREATE_PATH): {"agent_id": fake_agent_id()},
            ("GET", AGENTS_LIST_PATH): {"agents": [{"agent_id": fake_agent_id()}]},
            ("GET", PHONE_NUMBERS_LIST_PATH): {"phone_numbers": []},
        }
    )

    result = run_no_call_provisioning(
        api_key=credential,
        selected_ddi_path=selected,
        private_output_dir=private_dir,
        sanitized_output=sanitized_output,
        client=client,
        approval_given=True,
        create_agent=True,
        agent_name="CEDCO D02 Staging Agent",
        attempt_phone_import=False,
        confirm_sip_phone_schema=False,
    )

    captured = capsys.readouterr()
    assert credential not in captured.out
    assert credential not in captured.err
    assert result.agent_created is True
    assert result.agent_id_present is True
    assert result.phone_imported is False
    assert result.sanitized_summary["safety"]["outbound_call_endpoint_called"] is False
    assert credential not in sanitized_output.read_text(encoding="utf-8")
    assert fake_phone() not in sanitized_output.read_text(encoding="utf-8")
    selected.unlink()


def test_phone_import_is_blocked_when_schema_not_confirmed() -> None:
    credential = fake_new_credential()
    selected = Path(".local/ddi-candidates/test-selected-ddi.private.json")
    private_dir = Path(".local/provider-provisioning-private/test-schema")
    write_selected(selected)
    client = FakeNoCallClient(
        {
            ("GET", AGENTS_LIST_PATH): {"agents": []},
            ("GET", PHONE_NUMBERS_LIST_PATH): {"phone_numbers": []},
        }
    )

    result = run_no_call_provisioning(
        api_key=credential,
        selected_ddi_path=selected,
        private_output_dir=private_dir,
        client=client,
        approval_given=True,
        create_agent=False,
        agent_name="CEDCO D02 Staging Agent",
        attempt_phone_import=True,
        confirm_sip_phone_schema=False,
    )

    assert result.phone_import_attempted is False
    assert result.phone_imported is False
    assert result.blocker == "sip_phone_schema_uncertain"
    assert all(path != "/convai/phone-numbers" or method == "GET" for method, path, *_ in client.calls)
    selected.unlink()


def test_phone_import_uses_agent_private_file_and_official_payload() -> None:
    credential = fake_new_credential()
    selected = Path(".local/ddi-candidates/test-selected-ddi.private.json")
    private_dir = Path(".local/provider-provisioning-private/test-phone-import")
    agent_private = private_dir / "elevenlabs-agent.private.json"
    sanitized_output = private_dir / "phone-import.sanitized.json"
    write_selected(selected)
    write_agent_private(agent_private)
    opaque_value = "value" + "_redacted"
    client = FakeNoCallClient(
        {
            ("POST", PHONE_NUMBER_IMPORT_PATH): {"phone_number_id": fake_phone_id("P")},
            ("GET", AGENTS_LIST_PATH): {"agents": [{"agent_id": fake_agent_id()}]},
            ("GET", PHONE_NUMBERS_LIST_PATH): {"phone_numbers": [{"phone_number_id": fake_phone_id("P")}]},
        }
    )

    result = run_no_call_provisioning(
        api_key=credential,
        selected_ddi_path=selected,
        private_output_dir=private_dir,
        sanitized_output=sanitized_output,
        client=client,
        approval_given=True,
        create_agent=False,
        agent_name="CEDCO D02 Staging Agent",
        attempt_phone_import=True,
        confirm_sip_phone_schema=True,
        agent_private_file=agent_private,
        sip_domain="sip" + ".example.invalid",
        sip_username="user_redacted",
        sip_password=opaque_value,
        private_summary_filename="provider-auto-7-private-summary.json",
    )

    post_call = next(call for call in client.calls if call[0] == "POST" and call[1] == PHONE_NUMBER_IMPORT_PATH)
    payload = post_call[3]
    assert payload is not None
    assert payload["provider"] == "sip_trunk"
    assert payload["agent_id"] == fake_agent_id()
    assert payload["outbound_trunk_config"]["address"] == "sip" + ".example.invalid"
    assert payload["outbound_trunk_config"]["credentials"]["username"] == "user_redacted"
    assert payload["outbound_trunk_config"]["credentials"]["password"] == opaque_value
    assert payload["outbound_trunk_config"]["transport"] == "tls"
    assert payload["outbound_trunk_config"]["media_encryption"] == "required"
    assert result.phone_import_attempted is True
    assert result.phone_imported is True
    assert result.phone_number_id_present is True
    assert result.agent_association_attempted is True
    assert result.agent_association_result == "requested_in_import_payload"
    sanitized_text = sanitized_output.read_text(encoding="utf-8")
    assert fake_phone() not in sanitized_text
    assert fake_agent_id() not in sanitized_text
    assert fake_phone_id("P") not in sanitized_text
    assert credential not in sanitized_text
    selected.unlink()


def test_http_error_is_sanitized_without_ids_or_numbers() -> None:
    selected = Path(".local/ddi-candidates/test-selected-ddi.private.json")
    private_dir = Path(".local/provider-provisioning-private/test-error")
    write_selected(selected)
    client = FakeNoCallClient(
        {
            ("POST", AGENT_CREATE_PATH): ProvisioningHttpError(422, f"{fake_agent_id('C')} {fake_phone()}"),
            ("GET", AGENTS_LIST_PATH): {"agents": []},
            ("GET", PHONE_NUMBERS_LIST_PATH): {"phone_numbers": []},
        }
    )

    result = run_no_call_provisioning(
        api_key=fake_new_credential(),
        selected_ddi_path=selected,
        private_output_dir=private_dir,
        client=client,
        approval_given=True,
        create_agent=True,
        agent_name="CEDCO D02 Staging Agent",
        attempt_phone_import=False,
        confirm_sip_phone_schema=False,
    )

    assert result.blocker == "schema_or_validation_failed"
    assert fake_agent_id("C") not in json.dumps(result.sanitized_summary)
    assert fake_phone() not in json.dumps(result.sanitized_summary)
    selected.unlink()


def test_redact_string_removes_numbers_and_provider_ids() -> None:
    text = f"{fake_phone()} {fake_agent_id('D')} {fake_phone_id('Z')}"

    redacted = redact_string(text)

    assert fake_phone() not in redacted
    assert fake_agent_id("D") not in redacted
    assert fake_phone_id("Z") not in redacted
