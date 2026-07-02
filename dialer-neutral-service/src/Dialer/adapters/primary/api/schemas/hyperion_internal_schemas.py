"""Schemas for internal Hyperion dialer contracts."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HyperionConsent(BaseModel):
    granted: bool = Field(..., description="Must be true for any call contract.")


class HyperionDryRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str = Field(default="hyperion", min_length=1, max_length=80)
    source: str = Field(default="hyperion", min_length=1, max_length=80)
    safe_contact_ref: str = Field(..., min_length=3, max_length=160)
    consent: HyperionConsent
    consent_ref: str = Field(..., min_length=3, max_length=160)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)
    agent_ref: str | None = Field(
        default=None,
        description="Safe alias only, never a provider agent_id.",
    )
    dynamic_variables: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("dynamic_variables")
    @classmethod
    def _validate_dynamic_variables(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > 20:
            raise ValueError("dynamic_variables accepts at most 20 entries")
        for key, item in value.items():
            if not isinstance(key, str) or not isinstance(item, str):
                raise ValueError("dynamic_variables keys and values must be strings")
            if len(key) > 64 or len(item) > 512:
                raise ValueError("dynamic_variables key/value too long")
        return value


class HyperionDryRunResponse(BaseModel):
    status: Literal["dry_run_accepted"]
    idempotency_key: str
    internal_call_id: str
    blocked_reasons: list[str]
    would_call_provider: bool
    provider_egress: bool


class HyperionDispatchBlockedResponse(BaseModel):
    status: Literal["blocked"]
    reason: Literal["live_dispatch_disabled"]
    provider_egress: bool
    would_call_provider: bool


class InternalEndpointReadinessResponse(BaseModel):
    env: str
    idempotency_store_mode: str
    idempotency_ready: bool
    migration_ready: bool
    dry_run_ready: bool
    dispatch_ready: bool
    dispatch_blocked_reason: list[str]
    provider_egress_enabled: bool
    live_dispatch_enabled: bool
    providers: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str]
    blockers: list[str]
