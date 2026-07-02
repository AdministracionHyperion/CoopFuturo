from __future__ import annotations

import json
from pathlib import Path

from core.domain.post_call import sanitize_post_call_webhook_payload


FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "webhook"


def _fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def test_webhook_sanitizer_strips_transcript_audio_summary_analysis_and_raw_payload() -> None:
    sanitized = sanitize_post_call_webhook_payload(
        _fixture("with_transcript_audio_pii.synthetic.json")
    )

    blocked_content = set(sanitized["blocked_content"])
    assert "transcript" in blocked_content
    assert "audio_url" in blocked_content
    assert "audio" in blocked_content
    assert "summary" in blocked_content
    assert "analysis" in blocked_content
    assert "raw_payload" in blocked_content
    assert sanitized["policy"]["transcript_allowed"] is False
    assert sanitized["policy"]["audio_allowed"] is False
    assert sanitized["policy"]["raw_payload_allowed"] is False


def test_webhook_sanitizer_strips_sensitive_provider_and_call_values() -> None:
    sanitized = sanitize_post_call_webhook_payload(
        _fixture("with_transcript_audio_pii.synthetic.json")
    )

    blocked_sensitive = set(sanitized["blocked_sensitive"])
    assert "to_number" in blocked_sensitive
    assert "from_number" in blocked_sensitive
    assert "ddi" in blocked_sensitive
    assert "agent_id" in blocked_sensitive
    assert "phone_number_id" in blocked_sensitive
    assert "provider_id" in blocked_sensitive
    assert "api_key" in blocked_sensitive
    assert "sip_password" in blocked_sensitive


def test_webhook_sanitizer_keeps_only_allowlisted_metadata_and_event_hash() -> None:
    sanitized = sanitize_post_call_webhook_payload(
        _fixture("valid_call_failed.synthetic.json")
    )

    allowed = sanitized["allowed_metadata"]
    assert allowed["event_type"] == "post_call_failed"
    assert allowed["status"] == "failed"
    assert allowed["conversation_status"] == "failed"
    assert allowed["provider_status_class"] == "4xx"
    assert allowed["call_completed"] is False
    assert allowed["answered"] is False
    assert allowed["duration_sec"] == 0
    assert allowed["end_reason"] == "provider_rejected"
    assert allowed["sanitized_error_class"] == "provider_rejected_synthetic"
    assert "event_id" not in allowed
    assert "event_id_hash" in allowed
    assert sanitized["webhook_policy"]["synthetic_only"] is True
    assert sanitized["webhook_policy"]["signature_required"] is True
