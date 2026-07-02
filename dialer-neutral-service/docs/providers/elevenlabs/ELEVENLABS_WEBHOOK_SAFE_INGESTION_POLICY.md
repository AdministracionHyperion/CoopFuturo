# ElevenLabs Webhook Safe Ingestion Policy

## Default State

Webhook ingestion remains pending/internal. No public webhook is approved by D02-AUTO-15.

## Security Model

Any future webhook endpoint must:

- Verify provider signature before parsing business fields.
- Reject unsigned, stale, replayed, or malformed requests.
- Use a dedicated webhook secret reference, not a raw secret in repo.
- Persist only allowlisted metadata by default.
- Reject or isolate transcript, audio, summary, analysis, and raw payload fields unless a later
  approval explicitly enables those categories.
- Sanitize payloads before logs, metrics, database writes, or evidence generation.
- Avoid printing request bodies in application logs.

## Public Exposure Gate

Public webhook exposure requires a separate future approval loop. That loop must document URL,
authentication, replay protection, rate limiting, WAF/proxy assumptions, rollback, and incident
contacts.

## Default Persistence

Default webhook persistence is metadata-only:

- status and timestamps.
- duration and end reason.
- provider status class.
- answered/completed state.
- sanitized error class.

No transcript, audio, provider IDs, phone numbers, DDI values, API keys, SIP credentials, or raw
payloads may be versioned.
