# ElevenLabs Private Webhook VM Validation

## Scope

D02-AUTO-18B validates the private D02 post-call webhook endpoint on the real Contabo staging VM
using synthetic TEST_ONLY signed payloads only.

No provider calls were made. No public webhook was exposed. No real provider webhook was connected.
No transcript, audio, raw provider payload, phone number, DDI, provider ID, API key, SIP credential,
or runtime reference is included in this document.

## Runtime Boundary

| Control | Result |
| --- | --- |
| Dialer staging release | updated to D02-AUTO-17 dialer main |
| Endpoint bind/exposure | loopback/internal only |
| Public webhook | false |
| Real provider webhook | false |
| Provider egress | false |
| Live calls | false |
| Nginx touched | no |
| Firewall touched | no |
| TEST_ONLY config | created on VM, private file mode |

## Validation Matrix

| Case | Result |
| --- | --- |
| Valid signed synthetic event | pass |
| Missing signature | rejected |
| Invalid signature | rejected |
| Stale timestamp | rejected |
| Replay guard | pass |
| Missing idempotency | rejected |
| Same idempotency key and same payload | replay pass |
| Same idempotency key and different payload | conflict pass |
| Metadata-only sanitizer | pass |
| Transcript/audio stripping | pass |
| PII/provider ID stripping | pass |

## Result

VM private endpoint validation result: `passed`.

The runtime validation used loopback/internal access only. It does not approve public webhook
exposure, real provider callbacks, transcript QA, audio access, pilot traffic, provider egress, live
calls, or any additional outbound call.

## Next Gates

Private metadata-only provider webhook staging requires:

`APPROVE_PRIVATE_METADATA_ONLY_PROVIDER_WEBHOOK_STAGING`

Public staging exposure requires:

`APPROVE_PUBLIC_WEBHOOK_STAGING_EXPOSURE`
