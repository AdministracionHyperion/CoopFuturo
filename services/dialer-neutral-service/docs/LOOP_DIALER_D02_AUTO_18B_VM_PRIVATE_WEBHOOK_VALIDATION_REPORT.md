# D02-AUTO-18B VM Private Webhook Validation Report

D02-AUTO-18B validates the private D02 post-call webhook endpoint on the Contabo staging VM with
synthetic signed payloads only. The loop performs a dialer-only staging redeploy to the D02-AUTO-17
release when the previous VM release did not contain the endpoint.

| Item | Result |
| --- | --- |
| VM private endpoint validation attempted | yes |
| VM private endpoint validation result | passed |
| Dialer staging redeployed | yes |
| Endpoint enabled only in staging/synthetic | yes |
| Endpoint exposure | loopback/internal only |
| TEST_ONLY webhook config | created |
| Valid synthetic event | pass |
| Missing signature | rejected |
| Invalid signature | rejected |
| Stale timestamp | rejected |
| Replay guard | pass |
| Idempotency | pass |
| Sanitizer | pass |
| Transcript/audio stripping | pass |
| PII/provider ID stripping | pass |
| New calls attempted | no |
| Outbound-call endpoint called | no |
| Public webhook exposed | no |
| Real provider webhook connected | no |
| Provider egress | false |
| Live calls | false |

## Boundary

The VM validation does not authorize real provider payloads, public exposure, Nginx/firewall changes,
transcript QA, audio access, pilot traffic, or additional provider calls.
