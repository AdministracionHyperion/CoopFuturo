# D02-AUTO-16 Webhook Rehearsal Report

D02-AUTO-16 adds a synthetic webhook rehearsal after D02 controlled MVP Spanish validation and
D02-AUTO-15 post-validation hardening. The loop does not place calls, does not expose a public
webhook, does not access real transcript/audio, and does not process real provider payloads.

| Item | Result |
| --- | --- |
| Synthetic webhook fixtures | created |
| Signature validation | implemented |
| Missing/invalid/stale signature rejection | covered |
| Replay guard | implemented |
| Idempotency | implemented |
| Same key/same payload replay | covered |
| Same key/different payload conflict | covered |
| Metadata-only sanitizer | applied |
| Transcript/audio stripping | covered |
| PII/provider ID stripping | covered |
| Rehearsal command | `POST_CALL_WEBHOOK_REHEARSAL_PASSED` |
| Public webhook | not exposed |
| Provider egress | false |
| Live calls | false |

## Next Gate

The next recommended loop is controlled private webhook staging with synthetic fixtures only. Public
webhook exposure, transcript QA, audio access, pilot traffic, or any additional provider call remains
blocked behind separate approvals.
