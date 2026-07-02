import os
import sys

from dotenv import load_dotenv

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

load_dotenv()

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
ELEVENLABS_AGENT_ID = os.getenv("ELEVENLABS_AGENT_ID", "").strip()
WHATSAPP_ACCOUNT_ID = os.getenv("WHATSAPP_ACCOUNT_ID", "").strip()
WHATSAPP_PHONE_NUMBER = os.getenv("WHATSAPP_PHONE_NUMBER", "").strip()
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()


def enabled(name: str) -> bool:
    return os.getenv(name, "").strip().lower() == "true"


def mask_ref(value: str) -> str:
    if not value:
        return "not set"
    if len(value) <= 10:
        return "****"
    return f"{value[:4]}...{value[-4:]}"


def print_header():
    print()
    print("=" * 52)
    print("  ElevenLabs Agent - Safe Setup Check")
    print("=" * 52)
    print()


def check_env_vars():
    print("[CHECK] Environment variables\n")
    checks = {
        "ELEVENLABS_API_KEY": ELEVENLABS_API_KEY,
        "ELEVENLABS_AGENT_ID": ELEVENLABS_AGENT_ID,
        "WHATSAPP_ACCOUNT_ID": WHATSAPP_ACCOUNT_ID,
        "WHATSAPP_PHONE_NUMBER": WHATSAPP_PHONE_NUMBER,
        "WEBHOOK_SECRET": WEBHOOK_SECRET,
    }

    for name, value in checks.items():
        print(f"  {'[OK]' if value else '[MISSING]'} {name}: {mask_ref(value)}")
    print()


def verify_api_connection():
    if not enabled("ALLOW_ELEVENLABS_READONLY_API"):
        print("[API] Skipped. Set ALLOW_ELEVENLABS_READONLY_API=true for read-only checks.\n")
        return False

    if not ELEVENLABS_API_KEY or not ELEVENLABS_AGENT_ID:
        print("[API] Missing key or agent id.\n")
        return False

    try:
        from elevenlabs.client import ElevenLabs

        print(f"[API] Checking agent {mask_ref(ELEVENLABS_AGENT_ID)} in read-only mode...")
        client = ElevenLabs(api_key=ELEVENLABS_API_KEY)
        agent = client.conversational_ai.agents.get(agent_id=ELEVENLABS_AGENT_ID)
        print(f"  [OK] Agent name: {getattr(agent, 'name', 'N/A')}\n")
        return True
    except ImportError:
        print("  [FAIL] ElevenLabs SDK not installed. Run: pip install elevenlabs\n")
        return False
    except Exception as exc:
        print(f"  [FAIL] Read-only API check failed: {exc}\n")
        return False


def print_webhook_instructions():
    webhook_port = os.getenv("WEBHOOK_PORT", "8000")
    webhook_host = os.getenv("WEBHOOK_HOST", "127.0.0.1")

    print("=" * 50)
    print("  SAFE LOCAL WEBHOOK")
    print("=" * 50)
    print()
    print("1. Copy .env.example to .env only on your local machine.")
    print("2. Set WEBHOOK_SECRET and configure ElevenLabs HMAC auth.")
    print(f"3. Run: python webhook_server.py  (default http://{webhook_host}:{webhook_port})")
    print("4. Keep these flags false unless there is explicit approval:")
    print("   - ENABLE_ELEVENLABS_WHATSAPP_SEND")
    print("   - ENABLE_WHATSAPP_RPA")
    print("   - WHATSAPP_RPA_CONFIRM_SEND")
    print("   - ALLOW_ELEVENLABS_AGENT_MUTATION")
    print()


def main():
    print_header()
    check_env_vars()
    verify_api_connection()
    print_webhook_instructions()
    print("[DONE] Safe setup check complete.\n")


if __name__ == "__main__":
    main()
