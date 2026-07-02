from __future__ import annotations

from core.domain.post_call import sanitize_post_call_metadata_payload


def _sample_phone() -> str:
    return "+57" + "3001112233"


def _sample_agent_id() -> str:
    return "agent_" + "123456789abc"


def _sample_phone_number_id() -> str:
    return "phnum_" + "123456789abc"


def _sample_api_key() -> str:
    return "xi_" + "1234567890abcdef1234567890"


def test_metadata_only_sanitizer_removes_transcript_audio_summary_analysis_and_raw_payload() -> None:
    sanitized = sanitize_post_call_metadata_payload(
        {
            "status": "completed",
            "provider_status_class": "2xx",
            "duration_sec": 41,
            "end_reason": "agent_hangup",
            "answered": True,
            "transcript": [{"role": "agent", "text": "hola"}],
            "audio_url": "private-media-reference",
            "audio_b64": "base64-audio",
            "summary": "The user said private content.",
            "analysis": {"sentiment": "positive"},
            "rawPayload": {"everything": "raw"},
        }
    )

    assert sanitized["allowed_metadata"] == {
        "status": "completed",
        "provider_status_class": "2xx",
        "duration_sec": 41,
        "end_reason": "agent_hangup",
        "answered": True,
    }
    assert "transcript" in sanitized["blocked_content"]
    assert "audio_url" in sanitized["blocked_content"]
    assert "audio_b64" in sanitized["blocked_content"]
    assert "summary" in sanitized["blocked_content"]
    assert "analysis" in sanitized["blocked_content"]
    assert "rawPayload" in sanitized["blocked_content"]


def test_metadata_only_sanitizer_blocks_phone_provider_ids_and_api_keys() -> None:
    sanitized = sanitize_post_call_metadata_payload(
        {
            "metadata": {
                "duration_sec": 9,
                "to_number": _sample_phone(),
                "agent_id": _sample_agent_id(),
                "phone_number_id": _sample_phone_number_id(),
                "api_key": _sample_api_key(),
            },
            "conversation_id": "conv_" + "123456789abc",
            "status": "completed",
        }
    )

    assert sanitized["allowed_metadata"] == {"duration_sec": 9, "status": "completed"}
    assert "metadata.to_number" in sanitized["blocked_sensitive"]
    assert "metadata.agent_id" in sanitized["blocked_sensitive"]
    assert "metadata.phone_number_id" in sanitized["blocked_sensitive"]
    assert "metadata.api_key" in sanitized["blocked_sensitive"]
    assert "conversation_id" in sanitized["blocked_sensitive"]


def test_metadata_only_sanitizer_retains_nested_allowlisted_metadata() -> None:
    sanitized = sanitize_post_call_metadata_payload(
        {
            "event": {
                "metadata": {
                    "call_completed": True,
                    "duration_ms": 1200,
                    "end_reason": "completed",
                    "ignored_field": "not allowlisted",
                }
            },
            "timestamps": {"started_at": "2026-06-29T22:00:00Z", "ended_at": "2026-06-29T22:00:12Z"},
        }
    )

    assert sanitized["allowed_metadata"] == {
        "call_completed": True,
        "duration_ms": 1200,
        "end_reason": "completed",
        "timestamps_started_at": "2026-06-29T22:00:00Z",
        "timestamps_ended_at": "2026-06-29T22:00:12Z",
    }
    assert sanitized["policy"]["metadata_only"] is True
    assert sanitized["policy"]["transcript_allowed"] is False
    assert sanitized["policy"]["audio_allowed"] is False
