"""Schemas for internal WhatsApp notification contracts."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WhatsAppConsent(BaseModel):
    granted: bool = Field(..., description="Must be true before any WhatsApp send.")


class WhatsAppTextMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str = Field(default="coop-futuro", min_length=1, max_length=80)
    source: str = Field(default="dialer", min_length=1, max_length=80)
    safe_contact_ref: str = Field(..., min_length=3, max_length=160)
    to_number: str = Field(..., min_length=8, max_length=32)
    text: str = Field(..., min_length=1, max_length=4096)
    consent: WhatsAppConsent
    consent_ref: str = Field(..., min_length=3, max_length=160)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("metadata")
    @classmethod
    def _validate_metadata(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > 20:
            raise ValueError("metadata accepts at most 20 entries")
        return value


class WhatsAppMessageResponse(BaseModel):
    status: Literal["dry_run_accepted", "sent", "replayed"]
    idempotency_key: str
    notification_ref: str
    recipient_ref: str
    message_length: int
    provider_egress: bool
    would_send_provider: bool
    provider_message_ref: str | None = None
    provider_status_class: str | None = None
    blocked_reasons: list[str] = Field(default_factory=list)


class WhatsAppBlockedResponse(BaseModel):
    status: Literal["blocked"]
    reason: Literal["whatsapp_provider_egress_disabled"]
    provider_egress: bool
    would_send_provider: bool
    blockers: list[str] = Field(default_factory=list)


class WhatsAppReadinessResponse(BaseModel):
    provider_name: str
    provider_mode: str
    provider_egress_enabled: bool
    send_enabled: bool
    graph_api_url_present: bool
    phone_number_id_present: bool
    access_token_present: bool
    access_token_source: str
    dry_run_ready: bool
    live_ready: bool
    blockers: list[str]
    warnings: list[str]
