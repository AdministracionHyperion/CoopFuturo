from __future__ import annotations

from core.domain.security.redaction import (
    hash_phone,
    redact_sensitive,
    safe_provider_ref,
    sanitize_log_metadata,
)


def test_hash_phone_does_not_return_raw_phone() -> None:
    raw = "[PHONE_REDACTED]"

    hashed = hash_phone(raw)

    assert hashed.startswith("phone_sha256:")
    assert raw not in hashed


def test_sanitize_log_metadata_redacts_phone_token_and_secret() -> None:
    safe = sanitize_log_metadata(
        {
            "phone": "[PHONE_REDACTED]",
            "token": "<REDACTED_TOKEN>",
            "secret": "<REDACTED_SECRET>",
            "nested": {"email": "user@example.com"},
        }
    )

    assert safe["phone"].startswith("phone_sha256:")
    assert safe["token"] == "[REDACTED]"
    assert safe["secret"] == "[REDACTED]"
    assert safe["nested"]["email"] == "[REDACTED]"


def test_provider_ids_redacted_unless_safe_alias() -> None:
    raw_agent = "agent_REDACTEDREAL123456"

    assert raw_agent not in safe_provider_ref(raw_agent)
    assert safe_provider_ref("alias:main-agent") == "alias:main-agent"


def test_redact_sensitive_scrubs_embedded_values() -> None:
    raw = "call failed for user@example.com via agent_REDACTEDREAL123456"
    safe = redact_sensitive(raw)

    assert "user@example.com" not in safe
    assert "agent_REDACTEDREAL123456" not in safe
