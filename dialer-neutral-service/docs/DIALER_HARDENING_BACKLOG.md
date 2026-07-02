# Dialer Hardening Backlog

## P0

- DONE baseline: idempotency key contract, stable request hash, sanitized
  in-memory store, and Postgres store proposal for internal single-call
  contracts.
- DONE baseline: internal Hyperion dry-run and blocked dispatch are
  idempotency-aware.
- DONE baseline: dry-run endpoint for Hyperion.
- DONE baseline: webhook signature mandatory in prod.
- DONE baseline: `AUTH_JWT_SECRET` mandatory in prod.
- DONE baseline: no raw transcript/audio_b64/audio_url/raw payload in `outcome_data`.
- DONE baseline: internal Hyperion endpoint separated from demo/UI.
- DONE baseline: no-redial contract documented.
- DONE baseline: atomic contact claim helper + dispatcher integration baseline.
- DONE baseline: provider invocation is gated on successful contact claim.
- DONE baseline: runtime readiness gates for internal Hyperion endpoints.
- DONE baseline: idempotency store mode policy for memory vs Postgres.
- DONE baseline: production/staging blockers documented for sanitized runtime.
- DONE baseline: staging/sandbox readiness package and sanitized templates.
- FOLLOW-UP: stale `dispatching` recovery and durable dispatcher coordination.
- FOLLOW-UP: approved staging migration apply and Postgres idempotency wiring.
- FOLLOW-UP: dry-run-only staging infrastructure approval and evidence.

## P1

- Redis rate limit.
- Retry/DLQ activo o eliminado del contrato.
- Dispatcher durable.
- DONE baseline: logs PII-safe helper plus targeted high-risk call-site updates.
- Retention policy.
- Secret manager.
- Admin-only DDI management.

## P2

- Distributed queue.
- Metricas refinadas.
- OpenTelemetry/exporters.
- Multi-tenant formal.
