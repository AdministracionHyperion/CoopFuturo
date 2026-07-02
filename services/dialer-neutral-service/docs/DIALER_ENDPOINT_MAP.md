# Dialer Endpoint Map

Meta:

- `GET /`
- `GET /health`
- `GET /health/ready`

Auth:

- `POST /api/auth/login`
- `POST /api/auth/logout`
- `GET /api/auth/me`
- `POST /api/auth/sso/nextvoice`

Demo call:

- `POST /api/demo/call` - PELIGROSO: dispara llamada real si esta configurado.

Campaigns:

- `GET /api/campaigns/`
- `POST /api/campaigns/`
- `GET /api/campaigns/stats`
- `GET /api/campaigns/{campaign_id}`
- `POST /api/campaigns/{campaign_id}/contacts`
- `POST /api/campaigns/{campaign_id}/start` - PELIGROSO: inicia dispatcher y llamadas reales.
- `POST /api/campaigns/{campaign_id}/pause`
- `POST /api/campaigns/{campaign_id}/stop`
- `POST /api/campaigns/{campaign_id}/cancel`

Agents:

- `GET /api/agents/`
- `GET /api/agents/{agent_id}`

DDIs:

- `GET /api/ddis/`
- `GET /api/ddis/{phone_number_id}`
- `POST /api/ddis/` - sensible: administra/importa numeros SIP/DDI.

Calls:

- `GET /api/calls/`
- `GET /api/calls/by-conversation/{conversation_id}`

Scheduler:

- `GET /api/scheduler/`
- `GET /api/scheduler/schedule`
- `POST /api/scheduler/cps`
- `POST /api/scheduler/retrain`

Analytics:

- `GET /api/analytics/campaigns`
- `GET /api/analytics/amd-breakdown`
- `GET /api/analytics/hourly`

Webhooks:

- `POST /webhooks/call-completed`
- `POST /webhooks/call-status`

No se deben invocar endpoints peligrosos desde revisiones de arquitectura.
