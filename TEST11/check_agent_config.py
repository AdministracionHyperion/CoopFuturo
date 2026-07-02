import os

from dotenv import load_dotenv
from elevenlabs.client import ElevenLabs

load_dotenv()


def enabled(name: str) -> bool:
    return os.getenv(name, "").strip().lower() == "true"


def mask_ref(value: str) -> str:
    if not value:
        return "not set"
    if len(value) <= 10:
        return "****"
    return f"{value[:4]}...{value[-4:]}"


def main() -> int:
    api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    agent_id = os.getenv("ELEVENLABS_AGENT_ID", "").strip()

    if not enabled("ALLOW_ELEVENLABS_READONLY_API"):
        print("Blocked: set ALLOW_ELEVENLABS_READONLY_API=true to run read-only API checks.")
        return 2

    if not api_key or not agent_id:
        print("Missing ELEVENLABS_API_KEY or ELEVENLABS_AGENT_ID.")
        return 2

    print(f"Checking ElevenLabs agent {mask_ref(agent_id)} in read-only mode...")
    client = ElevenLabs(api_key=api_key)

    try:
        agent = client.conversational_ai.agents.get(agent_id=agent_id)
    except Exception as exc:
        print(f"Read-only agent check failed: {exc}")
        return 1

    conversation_config = getattr(agent, "conversation_config", None)
    llm_config = getattr(agent, "llm_config", None)

    print("Agent check completed.")
    print(f"Name: {getattr(agent, 'name', 'not reported')}")
    print(f"Conversation config present: {bool(conversation_config)}")
    print(f"LLM config present: {bool(llm_config)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
