from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tools.elevenlabs_first_controlled_call import (
    OUTBOUND_CALL_PATH,
    FirstCallPolicyError,
    build_outbound_call_payload,
    load_runtime_refs,
    run_first_controlled_call,
    validate_provider_request,
)


class FakeFirstCallClient:
    def __init__(self, response: dict[str, Any] | None = None) -> None:
        self.response = response or {
            "success": True,
            "conversation_id": "conv" + "_" + ("C" * 12),
            "sip_call_id": "sip" + "_" + ("S" * 12),
        }
        self.calls: list[tuple[str, str, str, dict[str, Any]]] = []

    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any]) -> Any:
        self.calls.append((method, path, api_key, payload))
        return self.response


def fake_agent_id() -> str:
    return "agent" + "_" + ("A" * 12)


def fake_phone_id() -> str:
    return "phnum" + "_" + ("P" * 12)


def fake_destination() -> str:
    return "+" + "".join(("1555", "123", "4567"))


def fake_selected_ddi() -> str:
    return "+" + "".join(("1555", "765", "4321"))


def fake_api_key() -> str:
    return "TEST_ONLY" + "_NEW_CREDENTIAL"


def write_runtime_refs(path: Path, association_status: str = "associated=true") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "agent_id": fake_agent_id(),
                "phone_number_id": fake_phone_id(),
                "selected_ddi": fake_selected_ddi(),
                "association_status": association_status,
                "api_key_stored": False,
                "sip_password_stored": False,
            }
        ),
        encoding="utf-8",
    )


def run_success(tmp_path: Path, client: FakeFirstCallClient | None = None):
    runtime_refs = Path(".local/provider-provisioning-private/provider-runtime-refs.private.json")
    private_result = Path(".local/first-call-private/provider-auto-11-first-call.private.json")
    sanitized = Path(".local/first-call-sanitized/provider-auto-11-first-call.sanitized.json")
    guard = Path(".local/first-call-private/provider-auto-11-one-call.guard.json")
    write_runtime_refs(runtime_refs)
    return run_first_controlled_call(
        api_key=fake_api_key(),
        destination_number=fake_destination(),
        client=client or FakeFirstCallClient(),
        approved_provider_egress=True,
        approved_first_controlled_call=True,
        confirmed_authorized_number=True,
        recording_policy="no-recording",
        runtime_refs_path=runtime_refs,
        private_result_path=private_result,
        sanitized_output=sanitized,
        guard_path=guard,
    )


def test_validate_provider_request_blocks_unknown_batch_and_non_sip_paths() -> None:
    with pytest.raises(FirstCallPolicyError):
        validate_provider_request("GET", "/convai/sip-trunk/outbound-call")
    with pytest.raises(FirstCallPolicyError):
        validate_provider_request("POST", "/convai/batch-calling")
    with pytest.raises(FirstCallPolicyError):
        validate_provider_request("POST", "/convai/twilio/outbound-call")
    with pytest.raises(FirstCallPolicyError):
        validate_provider_request("POST", "/convai/campaigns/start")


def test_validate_provider_request_allows_only_sip_outbound_call() -> None:
    validate_provider_request("POST", OUTBOUND_CALL_PATH)


def test_payload_uses_official_agent_phone_number_id_key() -> None:
    payload = build_outbound_call_payload(
        agent_id=fake_agent_id(),
        phone_number_id=fake_phone_id(),
        destination_number=fake_destination(),
    )

    assert payload == {
        "agent_id": fake_agent_id(),
        "agent_phone_number_id": fake_phone_id(),
        "to_number": fake_destination(),
    }


def test_refuses_without_provider_egress_approval(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    client = FakeFirstCallClient()

    result = run_first_controlled_call(
        api_key=fake_api_key(),
        destination_number=fake_destination(),
        client=client,
        approved_provider_egress=False,
        approved_first_controlled_call=True,
        confirmed_authorized_number=True,
        recording_policy="no-recording",
    )

    assert result.blocker == "provider_egress_approval_not_received"
    assert result.call_attempted is False
    assert client.calls == []


def test_refuses_without_first_call_approval(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    client = FakeFirstCallClient()

    result = run_first_controlled_call(
        api_key=fake_api_key(),
        destination_number=fake_destination(),
        client=client,
        approved_provider_egress=True,
        approved_first_controlled_call=False,
        confirmed_authorized_number=True,
        recording_policy="no-recording",
    )

    assert result.blocker == "first_call_approval_not_received"
    assert result.call_attempted is False
    assert client.calls == []


def test_refuses_without_authorized_number_confirmation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    client = FakeFirstCallClient()

    result = run_first_controlled_call(
        api_key=fake_api_key(),
        destination_number=fake_destination(),
        client=client,
        approved_provider_egress=True,
        approved_first_controlled_call=True,
        confirmed_authorized_number=False,
        recording_policy="no-recording",
    )

    assert result.blocker == "test_number_authorization_not_confirmed"
    assert result.call_attempted is False
    assert client.calls == []


def test_refuses_if_recording_policy_is_not_disabled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    client = FakeFirstCallClient()

    result = run_first_controlled_call(
        api_key=fake_api_key(),
        destination_number=fake_destination(),
        client=client,
        approved_provider_egress=True,
        approved_first_controlled_call=True,
        confirmed_authorized_number=True,
        recording_policy="recording-enabled",
    )

    assert result.blocker == "recording_policy_not_disabled"
    assert result.call_attempted is False
    assert client.calls == []


def test_refuses_batch_or_multiple_call_request(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    client = FakeFirstCallClient()

    result = run_first_controlled_call(
        api_key=fake_api_key(),
        destination_number=fake_destination(),
        client=client,
        approved_provider_egress=True,
        approved_first_controlled_call=True,
        confirmed_authorized_number=True,
        recording_policy="no-recording",
        max_calls=2,
    )

    assert result.blocker == "max_calls_must_equal_one"
    assert result.call_attempted is False
    assert client.calls == []


def test_success_writes_private_and_sanitized_without_leaking_values(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    client = FakeFirstCallClient()

    result = run_success(tmp_path, client)

    assert result.call_attempted is True
    assert result.call_request_accepted is True
    assert result.outbound_call_endpoint_called_count == 1
    assert len(client.calls) == 1
    sanitized_text = Path(".local/first-call-sanitized/provider-auto-11-first-call.sanitized.json").read_text(
        encoding="utf-8"
    )
    private_text = Path(".local/first-call-private/provider-auto-11-first-call.private.json").read_text(
        encoding="utf-8"
    )
    assert fake_destination() not in sanitized_text
    assert fake_selected_ddi() not in sanitized_text
    assert fake_agent_id() not in sanitized_text
    assert fake_phone_id() not in sanitized_text
    assert fake_api_key() not in sanitized_text
    assert fake_api_key() not in private_text


def test_spanish_validation_private_root_allowed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    runtime_refs = Path(".local/provider-provisioning-private/provider-runtime-refs.private.json")
    private_result = Path(".local/spanish-validation-private/provider-auto-14-spanish-call.private.json")
    guard = Path(".local/spanish-validation-private/provider-auto-14-one-call.guard.json")
    sanitized = Path(".local/spanish-validation-sanitized/provider-auto-14-spanish-call.sanitized.json")
    write_runtime_refs(runtime_refs)

    result = run_first_controlled_call(
        api_key=fake_api_key(),
        destination_number=fake_destination(),
        client=FakeFirstCallClient(),
        approved_provider_egress=True,
        approved_first_controlled_call=True,
        confirmed_authorized_number=True,
        recording_policy="no-recording",
        runtime_refs_path=runtime_refs,
        private_result_path=private_result,
        guard_path=guard,
        sanitized_output=sanitized,
        call_label="CEDCO D02 Spanish validation call",
    )

    assert result.call_attempted is True
    assert result.outbound_call_endpoint_called_count == 1
    assert private_result.exists()
    assert guard.exists()
    sanitized_text = sanitized.read_text(encoding="utf-8")
    sanitized_payload = json.loads(sanitized_text)
    assert sanitized_payload["request_sent"] is True
    assert sanitized_payload["provider_accepted"] is True
    assert sanitized_payload["outbound_call_called_once"] is True
    assert sanitized_payload["spanish_validation_call"] is True
    assert fake_destination() not in sanitized_text


def test_runtime_refs_loader_accepts_utf8_bom(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    runtime_refs = Path(".local/provider-provisioning-private/provider-runtime-refs.private.json")
    write_runtime_refs(runtime_refs)
    original = runtime_refs.read_text(encoding="utf-8")
    runtime_refs.write_text("\ufeff" + original, encoding="utf-8")

    refs = load_runtime_refs(runtime_refs)

    assert refs["agent_id"] == fake_agent_id()
    assert refs["phone_number_id"] == fake_phone_id()
    assert refs["selected_ddi"] == fake_selected_ddi()


def test_one_call_guard_blocks_second_attempt(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    first_client = FakeFirstCallClient()
    second_client = FakeFirstCallClient()

    first = run_success(tmp_path, first_client)
    second = run_success(tmp_path, second_client)

    assert first.outbound_call_endpoint_called_count == 1
    assert first_client.calls
    assert second.blocker == "one_call_guard_already_used"
    assert second.outbound_call_endpoint_called_count == 0
    assert second_client.calls == []


def test_outbound_call_requires_explicit_gate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    runtime_refs = Path(".local/provider-provisioning-private/provider-runtime-refs.private.json")
    write_runtime_refs(runtime_refs)
    client = FakeFirstCallClient()

    blocked = run_first_controlled_call(
        api_key=fake_api_key(),
        destination_number=fake_destination(),
        client=client,
        approved_provider_egress=True,
        approved_first_controlled_call=False,
        confirmed_authorized_number=True,
        recording_policy="no-recording",
        runtime_refs_path=runtime_refs,
    )
    allowed = run_first_controlled_call(
        api_key=fake_api_key(),
        destination_number=fake_destination(),
        client=client,
        approved_provider_egress=True,
        approved_first_controlled_call=True,
        confirmed_authorized_number=True,
        recording_policy="no-recording",
        runtime_refs_path=runtime_refs,
        private_result_path=Path(".local/first-call-private/allowed.private.json"),
        guard_path=Path(".local/first-call-private/allowed.guard.json"),
    )

    assert blocked.call_attempted is False
    assert allowed.call_attempted is True
    assert len(client.calls) == 1
    assert client.calls[0][1] == OUTBOUND_CALL_PATH
