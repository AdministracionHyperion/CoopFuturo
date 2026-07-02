from fastapi.testclient import TestClient

from dialer_app.main import app


client = TestClient(app)


def test_readiness_is_safe_by_default():
    response = client.get("/internal/dialer/readiness")
    assert response.status_code == 200
    body = response.json()
    assert body["provider_egress"] is False
    assert body["live_calls"] is False


def test_preflight_never_egresses_provider():
    response = client.post(
        "/internal/dialer/calls/preflight",
        json={
            "campaign_id": "camp_1",
            "leads": [
                {
                    "lead_id": "lead_1",
                    "phone": "+573002555948",
                    "first_name": "Capita",
                    "flujo": "A",
                    "consent": True,
                },
                {
                    "lead_id": "lead_2",
                    "phone": "+573123408608",
                    "first_name": "Demo",
                    "flujo": "B",
                    "consent": False,
                },
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["accepted"] == 1
    assert body["blocked"] == 1
    assert body["provider_egress"] is False


def test_dispatch_blocked_by_default():
    response = client.post(
        "/internal/dialer/calls/dispatch",
        json={
            "campaign_id": "camp_1",
            "agent_id": "agent_demo",
            "lead": {
                "lead_id": "lead_1",
                "phone": "+573002555948",
                "first_name": "Capita",
                "flujo": "A",
            },
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "blocked"
