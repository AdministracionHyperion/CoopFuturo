"""
========================================================
  ElevenLabs - Test del Flujo Post-Call -> WhatsApp
  ------------------------------------------------
  Simula un payload de webhook post-llamada y lo envia
  al servidor local para verificar que todo funciona.
========================================================
"""

import json
import sys
import time

# Fix encoding para Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import httpx


# -- Configuracion del test -------------------------------
SERVER_URL = "http://localhost:8000"
WEBHOOK_ENDPOINT = f"{SERVER_URL}/webhooks/post-call"


def create_mock_payload() -> dict:
    """Crea un payload de prueba que simula el webhook de ElevenLabs."""
    return {
        "type": "post_call_transcription",
        "event_timestamp": "2026-06-30T06:00:00Z",
        "data": {
            "conversation_id": "conv_test_abc123def456",
            "agent_id": "agent_test_xyz789",
            "status": "done",
            "transcript": [
                {
                    "role": "agent",
                    "message": "¡Hola! Bienvenido. ¿En qué puedo ayudarte hoy?",
                    "time_in_call_secs": 1.0,
                },
                {
                    "role": "user",
                    "message": "Hola, quiero información sobre sus servicios de consultoría.",
                    "time_in_call_secs": 3.5,
                },
                {
                    "role": "agent",
                    "message": "¡Por supuesto! Ofrecemos consultoría en transformación digital, automatización de procesos e inteligencia artificial. ¿Cuál te interesa más?",
                    "time_in_call_secs": 6.2,
                },
                {
                    "role": "user",
                    "message": "Me interesa la automatización de procesos. ¿Cuánto cuesta?",
                    "time_in_call_secs": 10.1,
                },
                {
                    "role": "agent",
                    "message": "Nuestros planes de automatización empiezan desde $500 mensuales. Incluyen análisis de procesos, implementación y soporte. ¿Te gustaría agendar una reunión para más detalles?",
                    "time_in_call_secs": 14.8,
                },
                {
                    "role": "user",
                    "message": "Sí, por favor. Mi correo es cliente@ejemplo.com",
                    "time_in_call_secs": 18.3,
                },
                {
                    "role": "agent",
                    "message": "Perfecto, te enviaré un enlace para agendar. ¿Algo más en lo que pueda ayudarte?",
                    "time_in_call_secs": 21.0,
                },
                {
                    "role": "user",
                    "message": "No, eso es todo. ¡Gracias!",
                    "time_in_call_secs": 23.5,
                },
                {
                    "role": "agent",
                    "message": "¡Gracias a ti! Que tengas un excelente día. ¡Hasta pronto!",
                    "time_in_call_secs": 25.0,
                },
            ],
            "call_duration_secs": 27.0,
            "has_audio": True,
            "has_user_audio": True,
            "has_response_audio": True,
        },
    }


def print_header():
    """Imprime el header del test."""
    print()
    print("=" * 52)
    print("  ElevenLabs - Test del Flujo Post-Call")
    print("=" * 52)
    print()


def test_health_check():
    """Verifica que el servidor esté corriendo."""
    print("1️⃣  Verificando que el servidor esté activo...")
    try:
        response = httpx.get(f"{SERVER_URL}/health", timeout=5.0)
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Servidor activo - Status: {data.get('status', 'unknown')}")
            checks = data.get("checks", {})
            for key, value in checks.items():
                status = "✅" if value else "❌"
                print(f"      {status} {key}")
            print()
            return True
        else:
            print(f"   ❌ Servidor respondió con status {response.status_code}")
            return False
    except httpx.ConnectError:
        print(f"   ❌ No se puede conectar a {SERVER_URL}")
        print("   💡 Asegúrate de que el servidor esté corriendo:")
        print("      python webhook_server.py")
        print()
        return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def test_webhook_post_call():
    """Envía un payload de prueba al webhook."""
    print("2️⃣  Enviando payload de prueba al webhook...")
    print(f"   📡 URL: {WEBHOOK_ENDPOINT}")
    print()

    payload = create_mock_payload()

    # Mostrar resumen del payload
    transcript = payload["data"]["transcript"]
    print(f"   📋 Payload de prueba:")
    print(f"      • Tipo: {payload['type']}")
    print(f"      • Conversation ID: {payload['data']['conversation_id']}")
    print(f"      • Mensajes: {len(transcript)}")
    print(f"      • Duración: {payload['data']['call_duration_secs']}s")
    print()

    try:
        response = httpx.post(
            WEBHOOK_ENDPOINT,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30.0,
        )

        print(f"   📨 Respuesta del servidor:")
        print(f"      • Status Code: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"      • Status: {data.get('status', 'unknown')}")
            print(f"      • Event Type: {data.get('event_type', 'unknown')}")
            print(f"      • Conversation: {data.get('conversation_id', 'unknown')}")

            whatsapp_result = data.get("whatsapp_result", {})
            if "error" in whatsapp_result:
                print(f"      ⚠️  WhatsApp: Error {whatsapp_result['error']}")
                print(f"         {whatsapp_result.get('detail', '')[:100]}")
            else:
                print(f"      ✅ WhatsApp: Mensaje enviado")

            print()
            return True
        else:
            print(f"      ❌ Error: {response.text[:200]}")
            return False

    except Exception as e:
        print(f"   ❌ Error enviando request: {e}")
        return False


def test_failure_webhook():
    """Prueba el webhook con un evento de fallo."""
    print("3️⃣  Probando webhook de fallo de llamada...")

    payload = {
        "type": "call_initiation_failure",
        "event_timestamp": "2026-06-30T06:00:00Z",
        "data": {
            "conversation_id": "conv_failed_test",
            "agent_id": "agent_test_xyz789",
            "status": "failed",
        },
    }

    try:
        response = httpx.post(
            WEBHOOK_ENDPOINT,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30.0,
        )

        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Fallo procesado: {data.get('status', 'unknown')}")
        else:
            print(f"   ❌ Error: {response.status_code}")

        print()
        return True

    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def main():
    """Ejecuta todos los tests."""
    print_header()

    # Test 1: Health check
    if not test_health_check():
        print("=" * 50)
        print("[FAIL] El servidor no esta corriendo. Ejecutalo primero:")
        print("   python webhook_server.py")
        print("=" * 50)
        sys.exit(1)

    # Test 2: Webhook post-call
    test_webhook_post_call()

    # Test 3: Webhook de fallo
    test_failure_webhook()

    # Resumen
    print("=" * 50)
    print("[OK] Tests completados")
    print()
    print("Proximos pasos:")
    print("   1. Configura tu .env con credenciales reales")
    print("   2. Usa ngrok para exponer el servidor")
    print("   3. Configura el webhook en el dashboard de ElevenLabs")
    print("   4. Haz una llamada real al agente")
    print("   5. Verifica que el WhatsApp llega")
    print("=" * 50)
    print()


if __name__ == "__main__":
    main()
