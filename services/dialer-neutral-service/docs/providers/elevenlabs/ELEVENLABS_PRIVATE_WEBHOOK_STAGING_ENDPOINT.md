# ElevenLabs Private Webhook Staging Endpoint

## Scope

D02-AUTO-17 adds a private staging-only synthetic endpoint for post-call webhook hardening:

`POST /internal/hyperion/webhooks/elevenlabs/post-call`

The endpoint is not a public provider webhook. It is intended for loopback or internal staging
validation with synthetic signed payloads only.

## Enablement Rules

The endpoint is disabled unless all of these conditions are true:

- runtime environment is staging-like or test;
- `DIALER_WEBHOOK_STAGING_SYNTHETIC_ENABLED=true`;
- `DIALER_WEBHOOK_PUBLIC_ENABLED=false`;
- signing material contains `TEST_ONLY`.

The endpoint rejects production mode, public-webhook mode, missing TEST_ONLY signing material, and
any request that fails authentication, replay, or idempotency checks.

## Request Contract

Required headers:

- `X-Hyperion-Webhook-Signature`;
- `X-Hyperion-Webhook-Timestamp`;
- `X-Hyperion-Webhook-Event-Id`;
- `Idempotency-Key`.

The body must be a JSON object and must be signed exactly as sent. Payloads are synthetic only. Real
ElevenLabs payloads, real provider secrets, phone numbers, DDI values, provider IDs, transcript,
audio, and raw payloads remain prohibited.

## Security Behavior

- Missing signature is rejected.
- Invalid signature is rejected.
- Stale timestamp is rejected.
- Missing idempotency key is rejected.
- Same idempotency key with the same payload returns an idempotent replay response.
- Same idempotency key with a different payload is rejected as a conflict.
- Replayed event IDs with new idempotency keys are rejected.
- Sanitized responses keep metadata only.
- Transcript, audio, summaries, analysis, raw payload, phone numbers, DDI, provider IDs, API-key
  fields, and SIP-secret fields are stripped from output.

## Staging Boundary

D02-AUTO-17 does not expose a public webhook, does not connect a real provider webhook, does not
place calls, does not enable provider egress, and does not enable live calls.

VM validation is allowed only through loopback or an internal staging network. Nginx, firewall,
certbot, public DNS, and real provider callbacks are out of scope.

## VM Validation

D02-AUTO-18B validated the endpoint on the Contabo staging VM using loopback/internal access and
TEST_ONLY signed payloads. The VM validation passed signature, replay, idempotency, and sanitizer
cases without public exposure, Nginx/firewall changes, provider egress, live calls, real provider
payloads, transcript, or audio.

## Provider Webhook Readiness

D02-AUTO-19 keeps the endpoint synthetic-only. Official provider capability discovery did not prove
that ElevenLabs can deliver real provider callbacks to private loopback/internal staging, did not
prove agent-only scope, and did not prove metadata-only delivery without transcript/audio risk.

Real provider webhook configuration was not attempted, no API key was requested, and no provider
payload was accessed.

## Next Gates

Private metadata-only provider webhook staging requires:

`APPROVE_PRIVATE_METADATA_ONLY_PROVIDER_WEBHOOK_STAGING`

Public staging exposure requires:

`APPROVE_PUBLIC_WEBHOOK_STAGING_EXPOSURE`

Real metadata-only provider webhook processing requires:

`APPROVE_REAL_PROVIDER_WEBHOOK_METADATA_ONLY`
