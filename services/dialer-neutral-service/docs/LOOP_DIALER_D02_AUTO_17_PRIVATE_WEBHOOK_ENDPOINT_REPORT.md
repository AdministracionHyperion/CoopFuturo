# D02-AUTO-17 Private Webhook Endpoint Report

D02-AUTO-17 promotes the D02 synthetic webhook rehearsal into a private staging endpoint contract.
The loop adds endpoint code, tests, and a local/CI rehearsal using only TEST_ONLY signed payloads.

No calls were made. No public webhook was exposed. No real provider webhook was connected. No
transcript, audio, real raw payload, phone number, DDI, provider ID, API key, SIP credential, or
runtime reference is stored in the repo.

| Item | Result |
| --- | --- |
| Private endpoint | implemented |
| Enabled only in staging/synthetic mode | yes |
| Public webhook exposure | no |
| Real provider webhook connection | no |
| Synthetic signed payload accepted | covered |
| Missing signature rejection | covered |
| Invalid signature rejection | covered |
| Stale timestamp rejection | covered |
| Replay guard | covered |
| Idempotency replay | covered |
| Idempotency conflict | covered |
| Metadata-only sanitizer | applied |
| Transcript/audio stripping | covered |
| PII/provider ID stripping | covered |
| Rehearsal command | `POST_CALL_WEBHOOK_PRIVATE_ENDPOINT_REHEARSAL_PASSED` |
| Provider egress | false |
| Live calls | false |

## VM Validation

VM private endpoint validation is allowed only if the endpoint is deployed without public exposure
and without touching Nginx or firewall configuration. If that cannot be done safely in the current
loop, local/CI endpoint rehearsal remains the accepted validation boundary and staging health must
remain PASS.

## Next Gate

The next recommended loop is controlled private staging deployment or public-webhook planning behind
explicit human approval. Public exposure, real provider callbacks, transcript QA, audio access, pilot
traffic, or any additional call remains blocked behind separate approvals.
