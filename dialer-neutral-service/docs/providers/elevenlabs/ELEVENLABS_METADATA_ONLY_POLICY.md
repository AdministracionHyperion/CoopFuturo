# ElevenLabs Metadata-Only Policy

## Default State

D02 post-call handling is metadata-only by default. This policy follows the PROVIDER-AUTO-14 Spanish
validation result and does not authorize new calls, transcript access, audio access, recording, or
webhook exposure.

## Allowed Metadata

Only these post-call fields may be persisted in versioned evidence by default:

- `status`
- `timestamp`, `started_at`, `ended_at`, `created_at`, `updated_at`, or `completed_at`
- `duration`, `duration_sec`, `duration_secs`, `duration_seconds`, `duration_ms`
- `end_reason`
- `provider_status_class`
- `call_attempted`
- `call_completed`
- `answered` or `unknown`
- `event_type`

## Disallowed By Default

The following must not be committed, pasted into issue comments, or included in repo evidence:

- Transcript or raw conversation text.
- Audio, recording URLs, or audio blobs.
- Provider summaries.
- Provider analysis fields.
- Raw provider payloads.
- Destination numbers, DDI values, provider IDs, API keys, SIP credentials, or `.env` values.

## Storage Boundary

Raw provider material, if ever approved in a later loop, must remain under ignored `.local` or an
approved secret/private storage backend. Repository evidence may contain only allowlisted metadata
and boolean/count/status-class summaries.

## Enforcement

The strict metadata sanitizer is `sanitize_post_call_metadata_payload`. The rehearsal command is:

```powershell
python scripts/post-call-sanitizer-rehearsal.py
```

It must print `POST_CALL_SANITIZER_REHEARSAL_PASSED`.

For synthetic webhook payloads, D02-AUTO-16 adds
`sanitize_post_call_webhook_payload` and:

```powershell
python scripts/post-call-webhook-rehearsal.py
```

It must print `POST_CALL_WEBHOOK_REHEARSAL_PASSED`. The webhook rehearsal remains synthetic-only and
does not expose a public webhook.
