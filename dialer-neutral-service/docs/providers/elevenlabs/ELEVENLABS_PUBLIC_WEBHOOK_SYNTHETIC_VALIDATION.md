# ElevenLabs Public Webhook Synthetic Validation

## Scope

D02-AUTO-21A validated the public staging webhook route using synthetic signed payloads only.

No real ElevenLabs payloads were used. No transcript or audio was accessed. No calls were made.

## Result

| Validation | Result |
| --- | --- |
| Public route reachable | PASS |
| Exact route is dedicated | PASS |
| Wrong webhook path rejected | PASS |
| Unsigned POST rejected | PASS |
| Invalid signature rejected | PASS |
| Valid signed synthetic POST accepted | PASS |
| Replay guard | PASS |
| Idempotency conflict | PASS |
| Sanitizer metadata-only output | PASS |
| Transcript/audio stripping | PASS |
| PII/provider ID stripping | PASS |
| Body size limit | PASS |
| Rollback and restore | PASS |

## Boundaries

The route remains synthetic-only. It must not be registered with ElevenLabs until the future real
provider metadata-only gate is approved.

Future gate:

`APPROVE_REAL_PROVIDER_WEBHOOK_METADATA_ONLY`

