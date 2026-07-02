# ElevenLabs Provider Webhook Durable Events

## D02-AUTO-23 Result

D02-AUTO-23 added durable metadata-only handling for the real provider webhook event currently
enabled in staging: `call_initiation_failure`.

No new calls were made. No outbound-call endpoint was called. No real provider payload, transcript,
audio, phone number, DDI, raw provider ID, API key, webhook secret, or SIP credential was accessed or
versioned.

## Durable Store

The store persists only:

- hashed event and idempotency references;
- event type and status classification;
- failure reason class if present;
- timestamp metadata;
- booleans indicating whether agent, phone, or conversation references were present;
- sanitizer version and metadata-only policy flags;
- processing, replay, idempotency, and audit status.

The schema intentionally has no columns for raw payload, transcript, audio, phone numbers, DDI, raw
provider IDs, API keys, webhook secrets, or SIP credentials.

## Validation

| Check | Result |
| --- | --- |
| Synthetic `call_initiation_failure` accepted | Passed |
| Durable event row persisted | Passed |
| Same idempotency key and same payload | Replayed |
| Same idempotency key and different payload | Conflict |
| Replay guard | Passed |
| Sanitizer | Passed |
| Transcript/audio stripping | Passed |
| PII/provider ID stripping | Passed |
| Audit record | Created |
| Public route synthetic validation | Passed |
| Provider egress | Disabled |
| Live calls | Disabled |

## Boundary

This validates durable handling for failure-event metadata only. It does not approve pilot traffic,
provider egress, live dispatch, transcript QA, audio access, raw provider payload persistence,
campaigns, batch calls, automatic retries, or customer calls.
