from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from core.domain.post_call import sanitize_post_call_outcome
from core.use_cases.record_call_outcome import RecordCallOutcomeUseCase


def test_outcome_sanitizer_removes_transcript_audio_and_raw_payload() -> None:
    payload = {
        "conversation_id": "conv_sanitized",
        "status": "completed",
        "transcript": [{"role": "agent", "text": "hi"}],
        "rawTranscript": "[REDACTED_TRANSCRIPT]",
        "audio_b64": "[REDACTED_AUDIO]",
        "audio_url": "https://example.invalid/audio/REDACTED",
        "audioUrl": "https://example.invalid/audio/REDACTED",
        "recordingUrl": "https://example.invalid/recording/REDACTED",
        "rawPayload": {"anything": "goes"},
        "metadata": {"duration_sec": 12, "token": "<REDACTED_TOKEN>"},
    }

    sanitized = sanitize_post_call_outcome(payload)

    assert "transcript" not in sanitized
    assert "rawTranscript" not in sanitized
    assert "audio_b64" not in sanitized
    assert "audio_url" not in sanitized
    assert "audioUrl" not in sanitized
    assert "recordingUrl" not in sanitized
    assert "rawPayload" not in sanitized
    assert "token" not in sanitized["metadata"]


def test_outcome_sanitizer_removes_phone_email_token_and_preserves_summary() -> None:
    sanitized = sanitize_post_call_outcome(
        {
            "conversation_id": "conv_sanitized",
            "summary": "Safe summary retained.",
            "phone": "[PHONE_REDACTED]",
            "email": "user@example.com",
            "token": "<REDACTED_TOKEN>",
            "metadata": {
                "safe_reason": "completed",
                "password": "<REDACTED_PASSWORD>",
            },
        }
    )

    assert sanitized["summary"] == "Safe summary retained."
    assert "phone" not in sanitized
    assert "email" not in sanitized
    assert "token" not in sanitized
    assert sanitized["metadata"] == {"safe_reason": "completed"}


class _FakeRepo:
    def __init__(self) -> None:
        self.completed_kwargs: dict[str, Any] | None = None
        self.call = SimpleNamespace(
            id="call_001",
            campaign_id="campaign_001",
            duration_sec=0,
            status=SimpleNamespace(value="initiated"),
            audio_gcs_url=None,
            transcript_gcs_url=None,
            transcript_summary=None,
            outcome_data={},
            initiated_at=None,
            ddi_number=None,
            agent_id="alias:agent",
            phone_to="[PHONE_REDACTED]",
        )

    async def get_by_conversation_id(self, conversation_id: str):
        assert conversation_id == "conv_sanitized"
        return self.call

    async def mark_completed(self, **kwargs):
        self.completed_kwargs = kwargs


@pytest.mark.asyncio
async def test_record_call_outcome_persists_sanitized_outcome_only() -> None:
    repo = _FakeRepo()
    use_case = RecordCallOutcomeUseCase(call_repo=repo)

    await use_case.execute(
        {
            "conversation_id": "conv_sanitized",
            "status": "completed",
            "summary": "Safe summary retained.",
            "transcript": [{"role": "agent", "text": "hi"}, {"role": "user", "text": "ok"}],
            "audio_b64": "[REDACTED_AUDIO]",
            "audio_url": "https://example.invalid/audio/REDACTED",
            "rawPayload": {"raw": True},
            "phone": "[PHONE_REDACTED]",
            "metadata": {
                "duration_sec": 7,
                "disconnection_reason": "agent_hangup",
                "apiKey": "<REDACTED_API_KEY>",
            },
        }
    )

    assert repo.completed_kwargs is not None
    outcome = repo.completed_kwargs["outcome_data"]
    assert outcome["summary"] == "Safe summary retained."
    assert outcome["metadata"] == {
        "duration_sec": 7,
        "disconnection_reason": "agent_hangup",
    }
    assert "transcript" not in outcome
    assert "audio_b64" not in outcome
    assert "audio_url" not in outcome
    assert "rawPayload" not in outcome
    assert "phone" not in outcome
