# Pilot runbook

## 1. Start local stack

```powershell
copy .env.example .env
docker compose -f infra/docker-compose.yml up --build
```

## 2. Load test leads

Use `POST /api/campaigns/upload` with JSON or CSV. Required fields:

- `lead_id`
- `phone`
- `first_name`
- `flujo`

Optional fields:

- `cupo`
- `universidad`
- `consent`

## 3. Preflight

Call `POST /api/campaigns/:id/preflight`. Expected response includes `provider_egress=false`.

## 4. Webhook rehearsal

Send a signed post-call payload to `POST /api/webhooks/elevenlabs`.

If `quiere_continuar=false`, no WhatsApp handoff is created.

If `quiere_continuar=true`, a pending handoff is stored and optionally sent to `WHATSAPP_HANDOFF_WEBHOOK_URL`.

## 5. Real-call gate

Do not enable real calls until the controlled pilot checklist passes and the operator approves the live call phrase.
