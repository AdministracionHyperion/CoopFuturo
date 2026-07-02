# D02-AUTO-21A Traefik Public Webhook Exposure Report

## Summary

D02-AUTO-21A exposed the D02 public staging webhook route through Traefik and validated it with
synthetic signed payloads only.

No provider webhook was connected. No ElevenLabs API key was used. No outbound calls were made.

## Results

- Ingress type: Traefik.
- Public route: active for the dedicated D02 webhook path.
- Wrong webhook path: rejected, no fallback 200.
- HMAC/timestamp validation: passed.
- Replay guard: passed.
- Idempotency guard: passed.
- Sanitizer: passed.
- Transcript/audio stripping: passed.
- PII/provider ID stripping: passed.
- Rate limit: configured.
- Body size limit: enforced.
- Rollback: validated and route restored.
- Provider egress: false.
- Live calls: false.
- Root password rotation status: accepted_risk_by_operator.

## Remaining No-Go

Real provider webhook connection remains blocked until:

`APPROVE_REAL_PROVIDER_WEBHOOK_METADATA_ONLY`

Transcript QA, audio access, provider egress for calls, and live calls remain no-go.
