from fastapi.testclient import TestClient

from whatsapp_rpa_app.main import app, build_whatsapp_web_url


client = TestClient(app)


def test_rpa_blocked_by_default():
    response = client.post(
        "/internal/whatsapp-rpa/send",
        json={
            "phone": "+573002555948",
            "message": "Hola, continuamos tu proceso CoopFuturo.",
            "adapter_mode": "rpa",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "blocked"
    assert body["provider_egress"] is False


def test_builds_whatsapp_web_url():
    url = build_whatsapp_web_url("+573002555948", "Hola CoopFuturo")
    assert "phone=573002555948" in url
    assert "Hola%20CoopFuturo" in url
