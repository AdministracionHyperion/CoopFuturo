# ElevenLabs Public Webhook Staging Blueprint

## Current State

This is a non-applied blueprint. D02-AUTO-20 does not expose a public route, does not modify Nginx,
does not touch firewall rules, does not configure ElevenLabs, does not connect a real provider
webhook, and does not place calls.

## Route Design

Future public staging exposure must use one exact route only:

`/webhooks/elevenlabs/post-call`

The route must proxy only to the existing private dialer endpoint:

`/internal/hyperion/webhooks/elevenlabs/post-call`

## Required Controls

- TLS required before any public exposure.
- POST only.
- Small request body limit.
- Conservative upstream timeout.
- HMAC signature required.
- Timestamp freshness required.
- Replay guard required.
- Idempotency key required.
- Sanitizer-first processing.
- Metadata-only persistence.
- Transcript/audio persistence disabled.
- Raw payload persistence disabled.
- Rate limit required.
- Access logs must be redacted metadata only.
- No raw request body logs.
- No query-string sensitive logs.
- Route kill switch required.
- Rollback template required.

## Not Approved

- No provider webhook registration.
- No provider API key use.
- No real provider payloads.
- No transcript/audio access.
- No calls.
- No provider egress.
- No live calls.

## Next Gate

The next loop may only open public staging exposure after:

`APPROVE_PUBLIC_WEBHOOK_STAGING_EXPOSURE`

Real provider webhook configuration remains a later gate:

`APPROVE_REAL_PROVIDER_WEBHOOK_METADATA_ONLY`

