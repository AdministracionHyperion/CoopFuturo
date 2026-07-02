# Hardening P0 Implementation

Scope: sanitized snapshot only. No VM, SSH, deploy, provider call, ElevenLabs
egress, real API key, real agent id, real phone number, DB migration apply,
audio or transcript was used.

Implemented baseline:

- Persistable idempotency domain contract, in-memory sanitized store and
  Postgres adapter proposal.
- Proposed SQL migration in `docs/migrations/001_idempotency_keys.sql`.
- Internal Hyperion dry-run endpoint at `POST /internal/hyperion/calls/dry-run`.
- Future live dispatch endpoint at `POST /internal/hyperion/calls/dispatch`, blocked.
- Production auth guard requiring `AUTH_JWT_SECRET`.
- Production webhook guard requiring `ELEVENLABS_WEBHOOK_SECRET`.
- Post-call outcome sanitizer before merging into `calls.outcome_data`.
- PII-safe logging helpers and targeted log call-site updates.
- Contact retry/idempotency contract documentation and repository claim helper.
- Focused pytest coverage for idempotency, dry-run, dispatch block, auth,
  webhook signature policy, outcome sanitization and logging redaction.

Operational status:

- Dry-run requires idempotency and does not call the provider.
- Dispatch requires idempotency and returns `403` with `live_dispatch_disabled`.
- Same key and same internal request replay the stored safe response.
- Same key with a different internal request returns `409`.
- Migration SQL is design-only and must not be applied from this snapshot.
- Demo and campaign-start endpoints were not exercised.
