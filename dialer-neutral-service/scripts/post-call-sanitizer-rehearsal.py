#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "Dialer"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from core.domain.post_call import sanitize_post_call_metadata_payload


def main() -> int:
    sample_phone = "+57" + "3001112233"
    sample_agent_id = "agent_" + "123456789abc"
    sample_phone_number_id = "phnum_" + "123456789abc"
    blocked_ref_value = "placeholder-value"
    sanitized = sanitize_post_call_metadata_payload(
        {
            "status": "completed",
            "duration_sec": 30,
            "end_reason": "agent_hangup",
            "provider_status_class": "2xx",
            "transcript": [{"role": "agent", "text": "private"}],
            "audio_url": "private-media-reference",
            "summary": "private summary",
            "analysis": {"private": True},
            "rawPayload": {"raw": True},
            "to_number": sample_phone,
            "agent_id": sample_agent_id,
            "phone_number_id": sample_phone_number_id,
            "api_key": blocked_ref_value,
        }
    )
    required_metadata = {
        "status": "completed",
        "duration_sec": 30,
        "end_reason": "agent_hangup",
        "provider_status_class": "2xx",
    }
    if sanitized["allowed_metadata"] != required_metadata:
        print("POST_CALL_SANITIZER_REHEARSAL_FAILED metadata")
        return 1
    if not {"transcript", "audio_url", "summary", "analysis", "rawPayload"}.issubset(
        set(sanitized["blocked_content"])
    ):
        print("POST_CALL_SANITIZER_REHEARSAL_FAILED content")
        return 1
    if not {"to_number", "agent_id", "phone_number_id", "api_key"}.issubset(
        set(sanitized["blocked_sensitive"])
    ):
        print("POST_CALL_SANITIZER_REHEARSAL_FAILED sensitive")
        return 1
    print("POST_CALL_SANITIZER_REHEARSAL_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
