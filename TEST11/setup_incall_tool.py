import os
import sys

import httpx
from dotenv import load_dotenv

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

load_dotenv()

API_KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
AGENT_ID = os.getenv("ELEVENLABS_AGENT_ID", "").strip()
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "").strip()


def enabled(name: str) -> bool:
    return os.getenv(name, "").strip().lower() == "true"


def mask_ref(value: str) -> str:
    if not value:
        return "not set"
    if len(value) <= 10:
        return "****"
    return f"{value[:4]}...{value[-4:]}"


def main() -> int:
    print("Configuring ElevenLabs in-call webhook tool...")

    if not enabled("ALLOW_ELEVENLABS_AGENT_MUTATION"):
        print("Blocked: set ALLOW_ELEVENLABS_AGENT_MUTATION=true to PATCH the ElevenLabs agent.")
        return 2

    if not API_KEY or not AGENT_ID:
        print("Missing ELEVENLABS_API_KEY or ELEVENLABS_AGENT_ID.")
        return 2

    if not WEBHOOK_URL.startswith("https://"):
        print("Blocked: WEBHOOK_URL must be a real HTTPS URL. No placeholder URL will be installed.")
        return 2

    in_call_url = f"{WEBHOOK_URL.rstrip('/')}/webhooks/in-call"
    headers = {
        "xi-api-key": API_KEY,
        "Content-Type": "application/json",
    }

    tool_payload = {
        "name": "guardar_datos_usuario",
        "description": "Llama a esta herramienta durante la conversacion cuando el usuario proporcione nombre y telefono.",
        "api_schema": {
            "url": in_call_url,
            "method": "POST",
            "request_headers": {"Content-Type": "application/json"},
            "request_body_schema": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Nombre proporcionado por el usuario.",
                    },
                    "phone_number": {
                        "type": "string",
                        "description": "Numero de telefono del usuario.",
                    },
                },
                "required": ["name", "phone_number"],
            },
        },
        "type": "webhook",
    }

    print(f"Fetching agent {mask_ref(AGENT_ID)} before mutation...")
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(
            f"https://api.elevenlabs.io/v1/convai/agents/{AGENT_ID}",
            headers=headers,
        )
        if resp.status_code != 200:
            print(f"Failed to fetch agent: HTTP {resp.status_code}")
            return 1

        agent_data = resp.json()
        conversation_config = agent_data.get("conversation_config", {})
        agent_section = conversation_config.get("agent", {})
        tools = agent_section.get("tools", [])

        for tool in tools:
            if tool.get("type") == "webhook" and tool.get("name") == "guardar_datos_usuario":
                tool.update(tool_payload)
                break
        else:
            tools.append(tool_payload)

        agent_section["tools"] = tools
        conversation_config["agent"] = agent_section

        patch_resp = client.patch(
            f"https://api.elevenlabs.io/v1/convai/agents/{AGENT_ID}",
            headers=headers,
            json={"conversation_config": conversation_config},
        )

    if patch_resp.status_code == 200:
        print("Agent updated with in-call webhook tool.")
        return 0

    print(f"Failed to update agent: HTTP {patch_resp.status_code}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
