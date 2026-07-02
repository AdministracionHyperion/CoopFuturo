import os
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


APPROVAL_PHRASE = "APPROVE_COOPFUTURO_LIVE_CALL"


class Lead(BaseModel):
    lead_id: str
    phone: str = Field(pattern=r"^\+[1-9]\d{7,14}$")
    first_name: str
    flujo: Literal["A", "B"]
    cupo: str | None = None
    universidad: str | None = None
    consent: bool = True


class PreflightRequest(BaseModel):
    campaign_id: str
    leads: list[Lead]


class DispatchRequest(BaseModel):
    campaign_id: str
    lead: Lead
    agent_id: str
    agent_phone_number_id: str | None = None
    approval_phrase: str | None = None


def enabled(name: str) -> bool:
    return os.getenv(name, "").strip().lower() == "true"


def provider_flags() -> dict[str, bool]:
    return {
        "provider_egress_enabled": enabled("PROVIDER_EGRESS_ENABLED"),
        "live_calls_enabled": enabled("LIVE_CALLS_ENABLED"),
        "amd_enabled": enabled("AMD_ENABLED"),
        "asr_enabled": enabled("ASR_ENABLED"),
    }


app = FastAPI(title="CoopFuturo Dialer", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "coopfuturo-dialer",
        "ts": datetime.now(timezone.utc).isoformat(),
        **provider_flags(),
    }


@app.get("/internal/dialer/readiness")
def readiness() -> dict:
    return {
        "ready": True,
        "provider": "elevenlabs",
        "provider_egress": enabled("PROVIDER_EGRESS_ENABLED"),
        "live_calls": enabled("LIVE_CALLS_ENABLED"),
        "asr": {
            "enabled": enabled("ASR_ENABLED"),
            "strategy": os.getenv("DDI_ROTATION_STRATEGY", "static"),
        },
        "amd": {
            "enabled": enabled("AMD_ENABLED"),
            "provider": os.getenv("AMD_PROVIDER", "elevenlabs"),
        },
    }


@app.post("/internal/dialer/calls/preflight")
def preflight(request: PreflightRequest) -> dict:
    accepted = [lead for lead in request.leads if lead.consent]
    blocked = len(request.leads) - len(accepted)
    reasons: list[str] = []
    if blocked:
        reasons.append("consent_or_opt_out_blocks_some_leads")
    return {
        "campaign_id": request.campaign_id,
        "accepted": len(accepted),
        "blocked": blocked,
        "provider_egress": False,
        "reasons": reasons,
    }


@app.post("/internal/dialer/calls/dispatch")
async def dispatch(request: DispatchRequest) -> dict:
    if not enabled("PROVIDER_EGRESS_ENABLED") or not enabled("LIVE_CALLS_ENABLED"):
        return {
            "status": "blocked",
            "reason": "provider_egress_or_live_calls_disabled",
            "provider_egress": False,
        }
    if request.approval_phrase != APPROVAL_PHRASE:
        raise HTTPException(status_code=403, detail="live_call_approval_phrase_required")
    if not request.lead.consent:
        raise HTTPException(status_code=400, detail="lead_has_no_call_consent")

    api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    phone_number_id = request.agent_phone_number_id or os.getenv("ELEVENLABS_AGENT_PHONE_NUMBER_ID", "").strip()
    if not api_key or not phone_number_id:
        raise HTTPException(status_code=503, detail="elevenlabs_runtime_config_missing")

    payload = {
        "agent_id": request.agent_id,
        "agent_phone_number_id": phone_number_id,
        "to_number": request.lead.phone,
        "conversation_initiation_client_data": {
            "dynamic_variables": {
                "_lead_id_": request.lead.lead_id,
                "_phone_number_": request.lead.phone,
                "_name_": request.lead.first_name,
                "_flujo_": request.lead.flujo,
                "_cupo_": request.lead.cupo or "",
                "_universidad_": request.lead.universidad or "",
            }
        },
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://api.elevenlabs.io/v1/convai/sip-trunk/outbound-call",
            headers={"xi-api-key": api_key, "content-type": "application/json"},
            json=payload,
        )

    return {
        "status": "sent" if response.is_success else "provider_error",
        "provider_status": response.status_code,
        "provider_egress": True,
    }
