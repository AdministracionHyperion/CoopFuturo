from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.r02_controlled_inbound_call import (
    APPROVAL_PHRASE,
    CALLER_AUTH_PHRASE,
    ManualCallObservation,
    run_controlled_inbound_call,
    validate_twilio_metadata_path,
)
from tools.r02_elevenlabs_twilio_number_agent_sync import R02_AGENT_NAME
from tests.unit.test_r02_elevenlabs_twilio_number_agent_sync import FakeTwilioClient

FAKE_TWILIO_ACCOUNT = "AC" + ("1" * 32)
FAKE_TWILIO_CRED = "_".join(["TEST", "ONLY", "TWILIO", "VALUE"])
FAKE_ELEVENLABS_KEY = "_".join(["TEST", "ONLY", "ELEVENLABS", "KEY"])


class FakeBoundElevenLabsClient:
    def __init__(self) -> None:
        self.agent_id = "agent_" + ("A" * 16)
        self.phone_id = "phnum_" + ("B" * 16)
        self.phone = "+" + "57" + "3001112233"

    def request_json(self, method: str, path: str, api_key: str, payload: dict[str, Any] | None = None) -> Any:
        if path == "/user":
            return {"ok": True}
        if path == "/convai/agents":
            return {"agents": [{"agent_id": self.agent_id, "name": R02_AGENT_NAME}]}
        if path == "/convai/phone-numbers":
            return {
                "phone_numbers": [
                    {
                        "phone_number": self.phone,
                        "phone_number_id": self.phone_id,
                        "provider": "twilio",
                        "assigned_agent": {"agent_id": self.agent_id, "name": R02_AGENT_NAME},
                    }
                ]
            }
        raise AssertionError(f"unexpected ElevenLabs call {method} {path}")


class FakeTwilioMetadataClient:
    def __init__(self, calls: list[dict[str, Any]]) -> None:
        self.calls = calls

    def get_json(self, path: str, account_sid: str, auth_token: str) -> Any:
        validate_twilio_metadata_path("GET", path)
        return {"calls": self.calls}


def _observation() -> ManualCallObservation:
    return ManualCallObservation(
        call_arrived=True,
        agent_answered=True,
        agent_spoke_spanish=True,
        first_message_correct=True,
        call_quality_acceptable=True,
        unexpected_behavior="none",
    )


def test_controlled_inbound_call_records_one_metadata_only_call(tmp_path: Path) -> None:
    call = {
        "direction": "inbound",
        "to": "+" + "57" + "3001112233",
        "from": "+" + "57" + "3009998877",
        "status": "completed",
        "duration": "31",
        "start_time": datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000"),
        "error_code": None,
        "sid": "CA" + ("1" * 32),
    }
    result = run_controlled_inbound_call(
        twilio_account_sid=FAKE_TWILIO_ACCOUNT,
        twilio_auth_token=FAKE_TWILIO_CRED,
        elevenlabs_api_key=FAKE_ELEVENLABS_KEY,
        approval_phrase=APPROVAL_PHRASE,
        caller_auth_phrase=CALLER_AUTH_PHRASE,
        observation=_observation(),
        twilio_inventory_client=FakeTwilioClient(phone="+" + "57" + "3001112233"),
        twilio_metadata_client=FakeTwilioMetadataClient([call]),
        elevenlabs_client=FakeBoundElevenLabsClient(),
        wait_seconds=0,
        private_root=tmp_path / ".local" / "r02-controlled-inbound-call",
        sanitized_output=tmp_path / ".local" / "r02-controlled-inbound-call" / "result.sanitized.json",
    )
    text = json.dumps(result)

    assert result["approval_gate_received"] is True
    assert result["caller_authorization_confirmed"] is True
    assert result["new_inbound_calls_attempted_count"] == 1
    assert result["twilio_call_direction"] == "inbound"
    assert result["twilio_call_status"] == "completed"
    assert result["classification_result"] == "INBOUND_CALL_VALIDATED_SPANISH_AGENT"
    assert result["safety"]["outbound_call_called"] is False
    assert result["safety"]["transcript_accessed"] is False
    assert "+" + "57" + "3001112233" not in text
    assert "CA" + ("1" * 32) not in text


def test_missing_gate_blocks_metadata_fetch(tmp_path: Path) -> None:
    result = run_controlled_inbound_call(
        twilio_account_sid=FAKE_TWILIO_ACCOUNT,
        twilio_auth_token=FAKE_TWILIO_CRED,
        elevenlabs_api_key=FAKE_ELEVENLABS_KEY,
        approval_phrase="NOPE",
        caller_auth_phrase=CALLER_AUTH_PHRASE,
        observation=_observation(),
        twilio_inventory_client=FakeTwilioClient(phone="+" + "57" + "3001112233"),
        twilio_metadata_client=FakeTwilioMetadataClient([]),
        elevenlabs_client=FakeBoundElevenLabsClient(),
        wait_seconds=0,
        private_root=tmp_path / ".local" / "r02-controlled-inbound-call",
        sanitized_output=tmp_path / ".local" / "r02-controlled-inbound-call" / "result.sanitized.json",
    )

    assert result["blocker"] == "approval_gate_not_received"
    assert result["new_inbound_calls_attempted_count"] == 0


def test_twilio_metadata_path_blocks_recordings_and_mutations() -> None:
    from tools.r02_elevenlabs_twilio_number_agent_sync import R02ProviderSyncPolicyError

    try:
        validate_twilio_metadata_path("GET", "/2010-04-01/Accounts/ACx/Recordings.json")
    except R02ProviderSyncPolicyError:
        pass
    else:  # pragma: no cover
        raise AssertionError("recordings path should be blocked")
