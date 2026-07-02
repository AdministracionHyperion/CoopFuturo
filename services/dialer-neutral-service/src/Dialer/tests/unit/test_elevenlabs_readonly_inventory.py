from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tools.elevenlabs_readonly_inventory import (
    InventoryHttpError,
    InventoryPolicyError,
    build_sanitized_candidate_summary,
    build_sanitized_inventory,
    collect_endpoint,
    country_region_hint,
    ensure_candidate_output_path,
    ensure_private_output_path,
    find_phone_candidate_records,
    redact_string,
    run_inventory,
    sanitize_value,
    validate_readonly_request,
)


class FakeReadonlyClient:
    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[tuple[str, str]] = []

    def get_json(self, path: str, api_key: str) -> Any:
        self.calls.append((path, api_key))
        value = self.responses.get(path)
        if isinstance(value, Exception):
            raise value
        return value if value is not None else {}


def test_rejects_non_get() -> None:
    with pytest.raises(InventoryPolicyError):
        validate_readonly_request("POST", "/convai/agents")


@pytest.mark.parametrize(
    "path",
    [
        "/convai/sip-trunk/outbound-call",
        "/batch-calling/submit",
        "/convai/agents/create",
        "/convai/agents/update",
        "/convai/agents/delete",
        "/convai/phone-numbers/post",
    ],
)
def test_rejects_mutation_paths(path: str) -> None:
    with pytest.raises(InventoryPolicyError):
        validate_readonly_request("GET", path)


def test_run_inventory_does_not_print_key(capsys: pytest.CaptureFixture[str]) -> None:
    credential = "TEST_ONLY" + "_READONLY_CREDENTIAL"
    client = FakeReadonlyClient({"/user": {"name": "sandbox"}})

    result = run_inventory(account_label="old", api_key=credential, client=client)

    captured = capsys.readouterr()
    assert credential not in captured.out
    assert credential not in captured.err
    assert result["safety"]["api_key_printed"] is False
    assert client.calls[0][1] == credential


def test_redacts_phone_numbers_and_provider_ids() -> None:
    phone = "+" + "15551234567"
    agent = "agent_" + ("A" * 12)
    phone_id = "phnum_" + ("B" * 12)

    redacted = redact_string(f"{phone} {agent} {phone_id}")

    assert phone not in redacted
    assert agent not in redacted
    assert phone_id not in redacted
    assert "PHONE_REDACTED" in redacted
    assert "AGENT_ID_REDACTED" in redacted
    assert "PHONE_NUMBER_ID_REDACTED" in redacted


def test_sanitize_value_redacts_sip_values_and_secret_fields() -> None:
    payload = {
        "xi_api_key": "TEST_ONLY" + "_VALUE",
        "sip_host": "sip.example.invalid",
        "agent_id": "agent_" + ("C" * 12),
        "phone_number_id": "phnum_" + ("D" * 12),
    }

    sanitized = sanitize_value(payload)

    assert sanitized["xi_api_key"] == "SECRET_REDACTED"
    assert sanitized["sip_host"] == "VALUE_REDACTED"
    assert sanitized["agent_id"] == "AGENT_ID_REDACTED"
    assert sanitized["phone_number_id"] == "VALUE_REDACTED"


def test_private_output_path_must_be_local() -> None:
    with pytest.raises(InventoryPolicyError):
        ensure_private_output_path(Path("provider-inventory-private/old.private.json"))

    allowed = ensure_private_output_path(
        Path(".local/provider-inventory-private/old-inventory.private.json")
    )
    assert allowed.as_posix().startswith(".local/provider-inventory-private")


def test_private_candidate_output_path_must_be_local() -> None:
    with pytest.raises(InventoryPolicyError):
        ensure_candidate_output_path(Path("ddi-candidates/old.private.json"))

    allowed = ensure_candidate_output_path(
        Path(".local/ddi-candidates/old-phone-candidates.private.json")
    )
    assert allowed.as_posix().startswith(".local/ddi-candidates")


def test_sanitized_output_contains_no_secret_or_real_values(tmp_path: Path) -> None:
    credential = "TEST_ONLY" + "_READONLY_CREDENTIAL"
    phone = "+" + "15551234567"
    agent = "agent_" + ("E" * 12)
    output = tmp_path / "inventory.sanitized.json"
    client = FakeReadonlyClient(
        {
            "/convai/agents": {"agents": [{"agent_id": agent, "name": "Agent"}]},
            "/convai/phone-numbers": {
                "phone_numbers": [{"phone_number": phone, "phone_number_id": "phnum_" + ("F" * 12)}]
            },
        }
    )

    result = run_inventory(
        account_label="new",
        api_key=credential,
        client=client,
        sanitized_output=output,
    )
    text = json.dumps(result) + output.read_text(encoding="utf-8")

    assert credential not in text
    assert phone not in text
    assert agent not in text
    assert "api_key_stored" in text
    assert result["safety"]["mutation_executed"] is False


def test_extract_phone_candidates_writes_private_and_sanitized_outputs(tmp_path: Path) -> None:
    credential = "TEST_ONLY" + "_READONLY_CREDENTIAL"
    phone = "+" + "15551234567"
    phone_id = "phnum_" + ("G" * 12)
    agent = "agent_" + ("H" * 12)
    private_output = Path(".local/ddi-candidates/test-old-phone-candidates.private.json")
    sanitized_output = tmp_path / "phone-candidates.sanitized.json"
    client = FakeReadonlyClient(
        {
            "/convai/phone-numbers": {
                "phone_numbers": [
                    {
                        "phone_number": phone,
                        "phone_number_id": phone_id,
                        "provider": "sip_trunk",
                        "supports_inbound": True,
                        "supports_outbound": False,
                        "assigned_agent": {"agent_id": agent},
                        "inbound_trunk": {"status": "present"},
                    }
                ]
            }
        }
    )

    run_inventory(
        account_label="old",
        api_key=credential,
        client=client,
        extract_phone_candidates=True,
        private_candidates_output=private_output,
        sanitized_candidates_output=sanitized_output,
    )
    private_text = private_output.read_text(encoding="utf-8")
    sanitized_text = sanitized_output.read_text(encoding="utf-8")

    assert phone in private_text
    assert phone_id in private_text
    assert phone not in sanitized_text
    assert phone_id not in sanitized_text
    assert agent not in sanitized_text
    assert credential not in private_text + sanitized_text
    assert '"total_phone_candidates_count": 1' in sanitized_text
    private_output.unlink()


def test_sanitized_candidate_summary_counts_categories() -> None:
    summary = build_sanitized_candidate_summary(
        "old",
        [
            {
                "provider": "sip_trunk",
                "country_region_hint": "country_code_57",
                "has_assigned_agent": True,
                "supports_inbound": True,
                "supports_outbound": False,
                "has_inbound_trunk": True,
                "has_outbound_trunk": False,
            },
            {
                "provider": "twilio",
                "country_region_hint": "country_code_1",
                "has_assigned_agent": False,
                "supports_inbound": None,
                "supports_outbound": True,
                "has_inbound_trunk": False,
                "has_outbound_trunk": True,
            },
        ],
    )

    assert summary["provider_type_counts"] == {"sip_trunk": 1, "twilio": 1}
    assert summary["agent_association_counts"] == {"assigned": 1, "unassigned": 1}
    assert summary["inbound_support_counts"] == {"true": 1, "false": 0, "unknown": 1}
    assert summary["outbound_support_counts"] == {"true": 1, "false": 1, "unknown": 0}
    assert summary["trunk_presence_counts"]["inbound_only"] == 1
    assert summary["trunk_presence_counts"]["outbound_only"] == 1
    assert summary["safety"]["phone_numbers_exposed"] is False
    assert summary["safety"]["provider_ids_exposed"] is False


def test_find_phone_candidate_records_handles_nested_provider_payload() -> None:
    phone = "+" + "15551234567"
    phone_id = "phnum_" + ("J" * 12)
    payload = {"data": {"records": [{"phone_number": phone, "phone_number_id": phone_id}]}}

    records = find_phone_candidate_records(payload)

    assert len(records) == 1
    assert records[0]["phone_number"] == phone
    assert records[0]["phone_number_id"] == phone_id


def test_country_region_hint_without_exposing_number() -> None:
    assert country_region_hint("+" + "57" + "3000000000") == "country_code_57"
    assert country_region_hint("+" + "1" + "5550000000") == "country_code_1"
    assert country_region_hint(None) == "unknown"


def test_handles_missing_endpoint_safely() -> None:
    credential = "TEST_ONLY" + "_READONLY_CREDENTIAL"
    client = FakeReadonlyClient({"/workspace": InventoryHttpError(404, "missing")})

    result = collect_endpoint(
        name="workspace",
        path="/workspace",
        api_key=credential,
        client=client,
    )

    assert result.status == "unavailable"
    assert result.http_status == 404
    assert result.error_category == "endpoint_not_found"


def test_build_sanitized_inventory_records_readonly_safety() -> None:
    result = build_sanitized_inventory("old", [])

    assert result["safety"]["mutation_executed"] is False
    assert result["safety"]["outbound_call_endpoint_called"] is False
    assert result["safety"]["provider_egress_for_calls"] is False
    assert result["safety"]["live_calls"] is False
