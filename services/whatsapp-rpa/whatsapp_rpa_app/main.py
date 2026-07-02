import os
import urllib.parse
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field


class RpaSendRequest(BaseModel):
    phone: str = Field(pattern=r"^\+[1-9]\d{7,14}$")
    message: str = Field(min_length=1, max_length=1200)
    adapter_mode: Literal["rpa"] = "rpa"


def enabled(name: str) -> bool:
    return os.getenv(name, "").strip().lower() == "true"


def mask_phone(value: str) -> str:
    digits = "".join(ch for ch in value if ch.isdigit())
    return "***" if len(digits) < 4 else f"***{digits[-4:]}"


app = FastAPI(title="CoopFuturo WhatsApp RPA Adapter", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "coopfuturo-whatsapp-rpa",
        "rpa_enabled": enabled("ENABLE_WHATSAPP_RPA") and enabled("WHATSAPP_RPA_CONFIRM_SEND"),
    }


@app.post("/internal/whatsapp-rpa/send")
async def send(request: RpaSendRequest) -> dict:
    if not enabled("ENABLE_WHATSAPP_RPA") or not enabled("WHATSAPP_RPA_CONFIRM_SEND"):
        return {
            "status": "blocked",
            "reason": "rpa_send_disabled",
            "provider_egress": False,
            "phone_ref": mask_phone(request.phone),
        }

    url = build_whatsapp_web_url(request.phone, request.message)
    return {
        "status": "manual_rpa_ready",
        "reason": "open_url_in_controlled_operator_browser",
        "provider_egress": False,
        "phone_ref": mask_phone(request.phone),
        "url": url,
    }


def build_whatsapp_web_url(phone: str, message: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    return f"https://web.whatsapp.com/send?phone={digits}&text={urllib.parse.quote(message)}"
