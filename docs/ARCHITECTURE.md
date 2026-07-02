# CoopFuturo scalable architecture

## System shape

CoopFuturo is split into four runtime surfaces:

- Dashboard CRM: operator UI, lead upload, campaign state, KPIs, and audit trail.
- Dialer service: safe preflight, queued dispatch, DDI selection, ASR/AMD flags, and ElevenLabs outbound calls.
- WhatsApp adapters: webhook first, RPA temporary, official Meta/BSP later.
- Infrastructure: Postgres, Redis, reverse proxy, health checks, and CI hygiene.

## Data flow

1. Operators upload leads into the dashboard CRM.
2. Leads are stored in Postgres with flow A/B, phone, name, consent, cupo, universidad, and metadata.
3. Preflight validates campaign readiness without provider egress.
4. Dialer workers dispatch calls only when provider and live-call flags are enabled.
5. ElevenLabs sends a signed post-call webhook.
6. Dashboard stores the provider event, updates lead status, and records a call attempt.
7. Only `quiere_continuar=true` creates a WhatsApp handoff.
8. WhatsApp is delivered by external webhook or isolated RPA until the official adapter is ready.

## Scaling rules

- Postgres is the source of truth.
- Redis handles queues, locks, rate limits, and short-lived idempotency.
- Provider adapters stay behind narrow interfaces.
- Runtime flags block real provider actions by default.
- Public repo files must stay sanitized.
