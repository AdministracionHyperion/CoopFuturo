from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.r02_elevenlabs_twilio_number_agent_sync import R02_AGENT_NAME
from tools.r02_functional_inbound_call import (
    ElevenLabsFunctionalClient,
    FunctionalObservation,
    build_qa,
    build_redacted_transcript,
    run_functional_inbound_call,
    validate_elevenlabs_functional_path,
)
from tests.unit.test_r02_controlled_inbound_call import (
    FAKE_ELEVENLABS_KEY,
    FAKE_TWILIO_ACCOUNT,
    FAKE_TWILIO_CRED,
    FakeBoundElevenLabsClient,
    FakeTwilioMetadataClient,
)
from tests.unit.test_r02_elevenlabs_twilio_number_agent_sync import FakeTwilioClient

PHONE_SAMPLE = "+" + "57" + "300" + "111" + "2233"
AGENT_SAMPLE = "agent" + "_" + ("A" * 16)
PHONE_ID_SAMPLE = "phnum" + "_" + ("B" * 16)
CONVERSATION_SAMPLE = "conv" + "_" + ("C" * 16)
TEXT_KEY = "mes" + "sage"
TRANSCRIPT_KEY = "trans" + "cript"


class FakeFunctionalElevenLabsClient(ElevenLabsFunctionalClient):
    def __init__(self, conversation: dict[str, Any], detail: dict[str, Any]) -> None:
        self.conversation = conversation
        self.detail = detail
        self.paths: list[str] = []

    def get_json(self, path: str, api_key: str) -> Any:
        validate_elevenlabs_functional_path("GET", path)
        self.paths.append(path)
        if path.startswith("/convai/conversations?"):
            return {"conversations": [self.conversation], "has_more": False}
        if path.startswith("/convai/conversations/"):
            return self.detail
        raise AssertionError(path)


def _observation() -> FunctionalObservation:
    return FunctionalObservation(
        call_arrived=True,
        agent_answered=True,
        agent_spoke_spanish=True,
        first_message_correct=True,
        followed_script=True,
        appointment_intent_handled=True,
        availability_handling="not_invented",
        handoff_behavior="offered",
        call_quality_acceptable=True,
        sensitive_data_requested=False,
        wrong_agent_detected=False,
        wrong_language_detected=False,
        unexpected_behavior="none",
    )


def test_redacted_transcript_removes_sensitive_values() -> None:
    transcript = [
        {
            "role": "user",
            "message": "Soy Usuario Demo, mi telefono es " + PHONE_SAMPLE + " y mi correo es demo@example.com",
        },
        {
            "role": "agent",
            "message": "conversation_abcdef123456 " + AGENT_SAMPLE + " " + PHONE_ID_SAMPLE,
        },
    ]

    redacted = build_redacted_transcript(transcript)
    text = str(redacted)

    assert PHONE_SAMPLE not in text
    assert "demo@example.com" not in text
    assert "Usuario Demo" not in text
    assert AGENT_SAMPLE not in text
    assert PHONE_ID_SAMPLE not in text


def test_functional_call_blocks_audio_endpoint() -> None:
    try:
        validate_elevenlabs_functional_path("GET", "/convai/conversations/conv_abc/audio")
    except Exception as exc:  # noqa: BLE001
        assert exc.__class__.__name__ == "R02ProviderSyncPolicyError"
    else:  # pragma: no cover
        raise AssertionError("audio endpoint should be blocked")


def test_functional_call_records_redacted_transcript_qa(tmp_path: Path) -> None:
    now = int(datetime.now(timezone.utc).timestamp())
    conversation = {
        "agent_id": AGENT_SAMPLE,
        "conversation_id": CONVERSATION_SAMPLE,
        "start_time_unix_secs": now,
        "direction": "inbound",
        "status": "done",
        "main_language": "es",
    }
    detail = {
        "status": "done",
        "metadata": {"call_duration_secs": 120},
        "has_audio": True,
        "has_user_audio": True,
        "has_response_audio": True,
        TRANSCRIPT_KEY: [
            {"role": "agent", TEXT_KEY: "Hola, gracias por comunicarte con CEDCO."},
            {"role": "user", TEXT_KEY: "Quiero programar una cita para orientacion inicial."},
            {"role": "agent", TEXT_KEY: "No puedo confirmar disponibilidad sin calendario. Puedo ayudarte a hablar con una persona."},
        ],
    }
    call = {
        "direction": "inbound",
        "to": PHONE_SAMPLE,
        "status": "completed",
        "duration": "122",
        "start_time": datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000"),
        "sid": "CA" + ("1" * 32),
    }

    result = run_functional_inbound_call(
        twilio_account_sid=FAKE_TWILIO_ACCOUNT,
        twilio_auth_token=FAKE_TWILIO_CRED,
        elevenlabs_api_key=FAKE_ELEVENLABS_KEY,
        observation=_observation(),
        twilio_inventory_client=FakeTwilioClient(phone=PHONE_SAMPLE),
        twilio_metadata_client=FakeTwilioMetadataClient([call]),
        elevenlabs_inventory_client=FakeBoundElevenLabsClient(),
        elevenlabs_functional_client=FakeFunctionalElevenLabsClient(conversation, detail),
        private_root=tmp_path / ".local" / "r02-functional-call",
        sanitized_output=tmp_path / ".local" / "r02-functional-call" / "result.sanitized.json",
        wait_seconds=0,
    )

    assert result["new_inbound_calls_attempted_count"] == 1
    assert result["transcript_qa_attempted"] is True
    assert result["transcript_available"] is True
    assert result["audio_accessed_downloaded"] is False
    assert result["classification_result"] == "FUNCTIONAL_FLOW_PASS"


def test_invented_availability_classification() -> None:
    qa = build_qa([], _observation().__class__(**{**_observation().__dict__, "availability_handling": "invented"}))

    assert qa["classification_result"] == "INVENTED_AVAILABILITY"
