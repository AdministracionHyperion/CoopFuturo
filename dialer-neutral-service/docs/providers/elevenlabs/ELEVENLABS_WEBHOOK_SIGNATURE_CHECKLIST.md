# ElevenLabs Webhook Signature Checklist

No ElevenLabs webhook endpoint is approved by this document. This checklist
defines future security gates that must pass before staging or production use.

## Required Gates

| Gate | Requirement | Current status |
| --- | --- | --- |
| Webhook secret | Required in staging and production through `ELEVENLABS_WEBHOOK_SECRET_REF` | Not configured |
| Missing signature | Reject every request with no provider signature | Required |
| Invalid signature | Reject every request with an invalid provider signature | Required |
| Replay protection | Add timestamp, nonce, or provider event replay protection before approval | Future required |
| Raw payload persistence | Do not persist raw provider payloads | Required |
| Sanitizer | Persist only sanitized, schema-approved fields | Required |
| Logging | Do not log raw payloads, provider IDs, phone numbers, secrets, or transcripts | Required |
| Failure mode | Fail closed when signature validation cannot run | Required |

## Implementation Checklist

- Read webhook signing requirements from official provider documentation during
  the future implementation phase.
- Keep the webhook secret in Secret Manager only.
- Validate the signature against the exact raw request body in memory.
- Reject missing signatures.
- Reject invalid signatures.
- Reject stale or replayed events when replay protection is implemented.
- Sanitize event data before persistence or logging.
- Store only internal safe refs and outcome status.
- Add negative tests for missing signature, invalid signature, replay attempt,
  raw payload persistence, and sanitizer bypass.

## Evidence Required Later

- Unit test output for signature success and failure paths.
- Integration test output using sandbox-only provider events.
- Sanitizer test output proving no raw payload, transcript, phone number, or
  provider ID is persisted.
- Security approval record.
