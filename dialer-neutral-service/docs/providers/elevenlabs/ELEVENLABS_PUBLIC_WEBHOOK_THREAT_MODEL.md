# ElevenLabs Public Webhook Threat Model

## Scope

D02-AUTO-20 defines a blueprint for future public staging webhook exposure. It does not expose a
public endpoint, configure ElevenLabs, connect a real provider webhook, use an API key, place calls,
or access transcript/audio.

## Threats And Controls

| Threat | Control |
| --- | --- |
| Public URL discovery | Unique staging path, POST-only route, no wildcard proxy, no directory listing. |
| Brute force | HMAC required, timestamp tolerance, rate limiting, conservative timeouts. |
| Replay | Signed timestamp, event replay guard, idempotency key required. |
| Invalid signatures | Reject before sanitizer or persistence. |
| Stale timestamps | Reject outside the allowed tolerance. |
| Idempotency conflicts | Same key/same payload may replay; same key/different payload conflicts. |
| Payload flooding | Small body size limit, rate limit, conservative upstream timeout. |
| Transcript/audio leakage | Sanitizer-first, metadata-only persistence, transcript/audio default NO-GO. |
| Raw payload logs | No raw body logging, no query-string logging, redacted metadata-only access logs. |
| Provider workspace scope risk | Do not connect real provider webhook until workspace impact is separately reviewed. |
| Metadata-only uncertainty | Keep real provider webhook NO-GO until metadata-only handling is approved. |
| Rollback failure | Keep a disable template, route kill switch, and staging validation checklist. |
| Root password pending | Treat as a blocker for any future public exposure loop. |

## Default State

- Public webhook: disabled.
- Real provider webhook: disconnected.
- Provider egress: false.
- Live calls: false.
- Transcript QA: disabled.
- Audio capture: disabled.
- Raw payload persistence: disabled.

## Required Future Gates

Public staging exposure requires:

`APPROVE_PUBLIC_WEBHOOK_STAGING_EXPOSURE`

Real provider metadata-only webhook configuration requires a later loop:

`APPROVE_REAL_PROVIDER_WEBHOOK_METADATA_ONLY`

