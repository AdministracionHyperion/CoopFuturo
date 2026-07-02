from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tools.elevenlabs_agent_localization_update import (
    AGENT_PRIVATE_PATH,
    APPROVAL_PHRASE,
    RUNTIME_REFS_PATH,
    SPANISH_FIRST_MESSAGE,
    SPANISH_PROMPT,
    SPANISH_TTS_MODEL_ID,
    AgentLocalizationHttpError,
    AgentLocalizationPolicyError,
    build_spanish_localization_payload,
    ensure_private_path,
    inspect_agent_after_update,
    load_agent_id,
    run_agent_localization_update,
    validate_agent_request,
)


class FakeAgentClient:
    def __init__(self, before: dict[str, Any] | None = None, after: dict[str, Any] | None = None) -> None:
        self.before = before or build_agent_payload("en")
        self.after = after or build_agent_payload("es", spanish=True)
        self.calls: list[tuple[str, str, str, dict[str, Any] | None]] = []

    def request_json(
        self,
        method: str,
        path: str,
        api_key: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        self.calls.append((method, path, api_key, payload))
        if method == "GET" and len([call for call in self.calls if call[0] == "GET"]) == 1:
            return self.before
        if method == "PATCH":
            return {"ok": True}
        return self.after


class ErrorAgentClient(FakeAgentClient):
    def request_json(
        self,
        method: str,
        path: str,
        api_key: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        self.calls.append((method, path, api_key, payload))
        raise AgentLocalizationHttpError(422, "agent_" + ("X" * 12))


def fake_agent_id() -> str:
    return "agent" + "_" + ("A" * 12)


def fake_phone_id() -> str:
    return "phnum" + "_" + ("P" * 12)


def fake_key() -> str:
    return "TEST_ONLY" + "_NEW_CREDENTIAL"


def build_agent_payload(language: str, *, spanish: bool = False) -> dict[str, Any]:
    return {
        "agent_id": fake_agent_id(),
        "conversation_config": {
            "agent": {
                "language": language,
                "first_message": SPANISH_FIRST_MESSAGE if spanish else "Hello, this is a controlled test.",
                "prompt": {
                    "prompt": SPANISH_PROMPT if spanish else "Always answer in English.",
                },
            },
            "tts": {"voice_id": "voice" + "_" + ("V" * 12)},
        },
    }


def write_private_refs() -> None:
    RUNTIME_REFS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RUNTIME_REFS_PATH.write_text(
        json.dumps(
            {
                "agent_id": fake_agent_id(),
                "phone_number_id": fake_phone_id(),
                "association_status": "associated=true",
            }
        ),
        encoding="utf-8",
    )
    AGENT_PRIVATE_PATH.write_text(
        json.dumps({"agent_response": {"agent_id": fake_agent_id()}}),
        encoding="utf-8",
    )


def test_validate_agent_request_allows_only_get_patch_agent_resource() -> None:
    validate_agent_request("GET", f"/convai/agents/{fake_agent_id()}")
    validate_agent_request("PATCH", f"/convai/agents/{fake_agent_id()}")
    validate_agent_request(
        "PATCH",
        f"/convai/agents/{fake_agent_id()}?enable_versioning_if_not_enabled=true",
    )

    with pytest.raises(AgentLocalizationPolicyError):
        validate_agent_request("POST", f"/convai/agents/{fake_agent_id()}")
    with pytest.raises(AgentLocalizationPolicyError):
        validate_agent_request("PATCH", "/convai/sip-trunk/outbound-call")
    with pytest.raises(AgentLocalizationPolicyError):
        validate_agent_request("PATCH", "/convai/phone-numbers")
    with pytest.raises(AgentLocalizationPolicyError):
        validate_agent_request("DELETE", f"/convai/agents/{fake_agent_id()}")


def test_private_paths_and_agent_id_must_stay_local(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(AgentLocalizationPolicyError):
        ensure_private_path(Path("provider-provisioning-private/agent.private.json"))

    write_private_refs()

    assert load_agent_id() == fake_agent_id()


def test_spanish_payload_updates_language_prompt_and_first_message_without_webhook() -> None:
    before = build_agent_payload("en")
    payload = build_spanish_localization_payload(before, "no-recording")

    agent = payload["conversation_config"]["agent"]
    assert agent["language"] == "es"
    assert agent["first_message"] == SPANISH_FIRST_MESSAGE
    assert agent["prompt"]["prompt"] == SPANISH_PROMPT
    assert "platform_settings" not in payload
    assert "asr" not in payload["conversation_config"]
    assert payload["conversation_config"]["tts"] == {"model_id": SPANISH_TTS_MODEL_ID}
    assert "voice_id" not in payload["conversation_config"]["tts"]
    assert "webhook" not in json.dumps(payload).lower()


def test_spanish_payload_refuses_recording_enabled() -> None:
    with pytest.raises(AgentLocalizationPolicyError):
        build_spanish_localization_payload(build_agent_payload("en"), "recording-enabled")


def test_run_refuses_without_approval_and_does_not_call_provider(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    client = FakeAgentClient()
    sanitized = Path(".local/provider-provisioning-sanitized/no-approval.sanitized.json")

    result = run_agent_localization_update(
        api_key=fake_key(),
        client=client,
        approval_phrase="NO",
        sanitized_output=sanitized,
    )

    assert result.update_attempted is False
    assert result.blocker == "approval_not_received"
    assert client.calls == []
    assert fake_key() not in sanitized.read_text(encoding="utf-8")


def test_run_updates_agent_and_writes_private_and_sanitized_without_leaking_values(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    write_private_refs()
    client = FakeAgentClient()
    sanitized = Path(".local/provider-provisioning-sanitized/agent-spanish-update.sanitized.json")

    result = run_agent_localization_update(
        api_key=fake_key(),
        client=client,
        approval_phrase=APPROVAL_PHRASE,
        sanitized_output=sanitized,
    )

    assert [call[0] for call in client.calls] == ["GET", "PATCH", "GET"]
    assert client.calls[1][1].endswith("?enable_versioning_if_not_enabled=true")
    assert result.backup_created is True
    assert result.update_attempted is True
    assert result.update_result == "success"
    assert result.spanish_configured == "true"
    assert result.first_message_spanish is True
    assert result.instructions_spanish is True
    assert result.recording_disabled is True
    assert result.webhook_pending is True
    sanitized_text = sanitized.read_text(encoding="utf-8")
    assert fake_key() not in sanitized_text
    assert fake_agent_id() not in sanitized_text
    assert fake_phone_id() not in sanitized_text
    assert SPANISH_FIRST_MESSAGE not in sanitized_text
    assert SPANISH_PROMPT not in sanitized_text


def test_http_error_is_sanitized(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    write_private_refs()

    result = run_agent_localization_update(
        api_key=fake_key(),
        client=ErrorAgentClient(),
        approval_phrase=APPROVAL_PHRASE,
    )

    assert result.update_result == "schema_or_validation_failed"
    assert result.blocker == "schema_or_validation_failed"
    assert fake_agent_id() not in json.dumps(result.sanitized_summary)


def test_inspection_detects_partial_spanish_without_language_flag() -> None:
    payload = build_agent_payload("en", spanish=True)

    checks = inspect_agent_after_update(payload)

    assert checks["spanish_configured"] == "partial"
    assert checks["first_message_spanish"] is True
    assert checks["instructions_spanish"] is True
