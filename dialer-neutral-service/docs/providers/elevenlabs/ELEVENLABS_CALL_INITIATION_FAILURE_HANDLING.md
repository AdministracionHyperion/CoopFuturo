# ElevenLabs Call Initiation Failure Handling

## Scope

The only real provider event enabled for D02 staging is `call_initiation_failure`.

D02-AUTO-23 handles that event as metadata-only:

- authenticate the signed webhook request;
- enforce replay and idempotency controls;
- sanitize the payload before persistence;
- store only durable metadata and hashes;
- create an audit record;
- return a safe response.

## Stored Metadata

Allowed persisted fields are limited to event type, status class, failure class, timestamps,
reference-present booleans, sanitizer version, processing status, replay status, idempotency status,
and audit status.

Raw provider payloads, transcripts, audio, summaries, analysis, phone numbers, DDI values, raw
provider IDs, API keys, webhook secrets, and SIP credentials are not persisted.

## Staging Validation

Synthetic real-provider-mode payloads validated:

- valid `call_initiation_failure` persisted;
- same idempotency and same payload replayed safely;
- same idempotency and different payload returned conflict;
- transcript/audio fields were stripped;
- PII/provider ID fields were stripped;
- audit record was created.

No real provider payload was consumed and no calls were made.
