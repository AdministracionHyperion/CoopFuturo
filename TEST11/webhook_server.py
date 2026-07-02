import asyncio
import hashlib
import hmac
import json
import logging
import os
import subprocess
import sys
from datetime import datetime, timezone

import httpx
from dotenv import load_dotenv
from fastapi import Header, HTTPException, Request
from fastapi import FastAPI
from pydantic import BaseModel

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

load_dotenv()

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
ELEVENLABS_AGENT_ID = os.getenv("ELEVENLABS_AGENT_ID", "").strip()
WHATSAPP_ACCOUNT_ID = os.getenv("WHATSAPP_ACCOUNT_ID", "").strip()
WHATSAPP_PHONE_NUMBER = os.getenv("WHATSAPP_PHONE_NUMBER", "").strip()
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("elevenlabs-webhook")

app = FastAPI(
    title="ElevenLabs Post-Call Webhook to WhatsApp",
    description="Safe-by-default local webhook prototype.",
    version="1.1.0",
)


class TranscriptEntry(BaseModel):
    role: str
    message: str
    time_in_call_secs: float | None = None


class WebhookData(BaseModel):
    conversation_id: str
    agent_id: str | None = None
    status: str | None = None
    transcript: list[TranscriptEntry] | None = None
    call_duration_secs: float | None = None
    has_audio: bool | None = None
    has_user_audio: bool | None = None
    has_response_audio: bool | None = None


class WebhookPayload(BaseModel):
    type: str
    event_timestamp: str | None = None
    data: WebhookData


class InCallData(BaseModel):
    name: str
    phone_number: str


def enabled(name: str) -> bool:
    return os.getenv(name, "").strip().lower() == "true"


def mask_ref(value: str) -> str:
    if not value:
        return "not set"
    if len(value) <= 10:
        return "****"
    return f"{value[:4]}...{value[-4:]}"


def mask_phone(value: str) -> str:
    digits = "".join(filter(str.isdigit, value))
    if len(digits) < 4:
        return "***"
    return f"***{digits[-4:]}"


def verify_webhook_signature(raw_body: bytes, signature: str, secret: str) -> bool:
    if not signature or not secret:
        return False

    try:
        parts: dict[str, str] = {}
        for part in signature.split(","):
            key, value = part.split("=", 1)
            parts[key.strip()] = value.strip()

        timestamp = parts.get("t", "")
        expected_hash = parts.get("v1", "")
        if not timestamp or not expected_hash:
            return False

        signed_payload = f"{timestamp}.{raw_body.decode('utf-8')}"
        computed_hash = hmac.new(
            secret.encode("utf-8"),
            signed_payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(computed_hash, expected_hash)
    except Exception:
        return False


def require_signed_webhook(raw_body: bytes, signature: str | None) -> None:
    if not WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="WEBHOOK_SECRET is required")
    if not signature:
        raise HTTPException(status_code=401, detail="Missing webhook signature")
    if not verify_webhook_signature(raw_body, signature, WEBHOOK_SECRET):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")


def format_transcript(transcript: list[TranscriptEntry]) -> str:
    if not transcript:
        return "No transcript available."

    lines: list[str] = []
    for entry in transcript:
        role_label = "Usuario" if entry.role == "user" else "Agente"
        time_str = ""
        if entry.time_in_call_secs is not None:
            minutes = int(entry.time_in_call_secs // 60)
            seconds = int(entry.time_in_call_secs % 60)
            time_str = f" [{minutes:02d}:{seconds:02d}]"
        lines.append(f"{role_label}{time_str}: {entry.message}")
    return "\n".join(lines)


def build_whatsapp_message(payload: WebhookPayload) -> str:
    now = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    conversation_id = payload.data.conversation_id
    transcript = payload.data.transcript or []

    total_messages = len(transcript)
    user_messages = sum(1 for item in transcript if item.role == "user")
    agent_messages = sum(1 for item in transcript if item.role == "agent")

    duration_str = "N/A"
    if payload.data.call_duration_secs:
        mins = int(payload.data.call_duration_secs // 60)
        secs = int(payload.data.call_duration_secs % 60)
        duration_str = f"{mins}m {secs}s"

    return (
        "Resumen de llamada finalizada\n"
        "------------------------------\n"
        f"Conversacion: {conversation_id[:12]}...\n"
        f"Fecha: {now}\n"
        f"Duracion: {duration_str}\n"
        f"Mensajes: {total_messages} (usuario={user_messages}, agente={agent_messages})\n\n"
        f"Transcripcion:\n{format_transcript(transcript)}\n\n"
        "Procesado automaticamente"
    )


async def send_whatsapp_message(phone_number: str, message: str) -> dict:
    if not enabled("ENABLE_ELEVENLABS_WHATSAPP_SEND"):
        logger.info("WhatsApp send blocked by ENABLE_ELEVENLABS_WHATSAPP_SEND=false")
        return {"status": "blocked", "reason": "elevenlabs_whatsapp_send_disabled"}

    missing = [
        name
        for name, value in {
            "ELEVENLABS_API_KEY": ELEVENLABS_API_KEY,
            "WHATSAPP_ACCOUNT_ID": WHATSAPP_ACCOUNT_ID,
            "WHATSAPP_PHONE_NUMBER": phone_number,
        }.items()
        if not value
    ]
    if missing:
        return {"status": "blocked", "reason": "missing_config", "missing": missing}

    url = "https://api.elevenlabs.io/v1/convai/whatsapp/outbound-message"
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
    }
    payload = {
        "whatsapp_account_id": WHATSAPP_ACCOUNT_ID,
        "phone_number": phone_number,
        "message": message,
    }

    logger.info("Sending WhatsApp message to %s", mask_phone(phone_number))
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, headers=headers, json=payload)

    if response.status_code in (200, 201):
        return response.json() if response.text else {"status": "sent"}

    return {"status": "error", "code": response.status_code, "detail": response.text}


@app.get("/")
async def root():
    return {
        "status": "online",
        "service": "ElevenLabs Post-Call Webhook to WhatsApp",
        "agent_ref": mask_ref(ELEVENLABS_AGENT_ID),
        "whatsapp_configured": bool(WHATSAPP_ACCOUNT_ID and WHATSAPP_PHONE_NUMBER),
        "send_enabled": enabled("ENABLE_ELEVENLABS_WHATSAPP_SEND"),
        "rpa_enabled": enabled("ENABLE_WHATSAPP_RPA") and enabled("WHATSAPP_RPA_CONFIRM_SEND"),
    }


@app.get("/health")
async def health_check():
    checks = {
        "api_key": bool(ELEVENLABS_API_KEY),
        "agent_id": bool(ELEVENLABS_AGENT_ID),
        "whatsapp_account_id": bool(WHATSAPP_ACCOUNT_ID),
        "whatsapp_phone": bool(WHATSAPP_PHONE_NUMBER),
        "webhook_secret": bool(WEBHOOK_SECRET),
        "send_enabled": enabled("ENABLE_ELEVENLABS_WHATSAPP_SEND"),
        "rpa_enabled": enabled("ENABLE_WHATSAPP_RPA") and enabled("WHATSAPP_RPA_CONFIRM_SEND"),
    }
    return {
        "status": "configured" if all(checks.values()) else "safe_or_misconfigured",
        "checks": checks,
    }


@app.post("/webhooks/post-call")
async def receive_post_call_webhook(
    request: Request,
    elevenlabs_signature: str | None = Header(None, alias="ElevenLabs-Signature"),
):
    raw_body = await request.body()
    require_signed_webhook(raw_body, elevenlabs_signature)

    try:
        body = json.loads(raw_body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event_type = body.get("type", "")
    logger.info("Webhook received: type=%s", event_type)

    if event_type == "post_call_transcription":
        payload = WebhookPayload(**body)
        whatsapp_message = build_whatsapp_message(payload)
        result = await send_whatsapp_message(WHATSAPP_PHONE_NUMBER, whatsapp_message)
        return {
            "status": "processed",
            "event_type": event_type,
            "conversation_ref": mask_ref(payload.data.conversation_id),
            "whatsapp_result": result,
        }

    if event_type == "call_initiation_failure":
        error_msg = "Fallo en llamada. Revisa el dashboard de ElevenLabs."
        result = await send_whatsapp_message(WHATSAPP_PHONE_NUMBER, error_msg)
        return {"status": "failure_event_processed", "event_type": event_type, "whatsapp_result": result}

    return {"status": "ignored", "event_type": event_type}


@app.post("/webhooks/in-call")
async def receive_in_call_webhook(data: InCallData):
    if not enabled("ENABLE_WHATSAPP_RPA") or not enabled("WHATSAPP_RPA_CONFIRM_SEND"):
        return {
            "status": "blocked",
            "reason": "rpa_send_disabled",
            "message": "WhatsApp RPA is disabled by configuration.",
        }

    message = f"test {data.name}, espero estes bien."
    script_path = os.path.join(os.path.dirname(__file__), "whatsapp_rpa.py")
    subprocess.Popen(
        [sys.executable, script_path, data.phone_number, message],
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0,
    )
    return {"status": "queued", "phone_ref": mask_phone(data.phone_number)}


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("WEBHOOK_PORT", "8000"))
    host = os.getenv("WEBHOOK_HOST", "127.0.0.1")
    logger.info("Starting webhook server on http://%s:%s", host, port)
    uvicorn.run(
        "webhook_server:app",
        host=host,
        port=port,
        reload=False,
        log_level="info",
    )
