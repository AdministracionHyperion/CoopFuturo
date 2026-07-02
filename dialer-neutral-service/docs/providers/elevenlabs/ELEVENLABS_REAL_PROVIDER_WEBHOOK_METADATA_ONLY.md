# ElevenLabs Real Provider Webhook Metadata-Only

## D02-AUTO-22 Result

Real provider webhook metadata-only staging is **connected with strict scope**.

The operator provided `APPROVE_REAL_PROVIDER_WEBHOOK_METADATA_ONLY`, and the public staging webhook
route was revalidated with signed payloads. Follow-up provider schema review found an agent-level
workspace override path, so D02-AUTO-22 created one HMAC webhook and attached it only to the staging
agent override.

The configured event set is limited to `call_initiation_failure`. Transcript and audio events are
not enabled. No real provider payload was received, no transcript or audio was accessed, and no
provider call was made.

## Safety Outcome

| Control | Result |
| --- | --- |
| Approval phrase received | Yes |
| API key storage | No |
| API key printed | No |
| Provider webhook config attempted | Yes |
| Provider webhook connected | Yes, agent-level override |
| Configured provider event | `call_initiation_failure` only |
| Transcript event enabled | No |
| Audio event enabled | No |
| Webhook secret created in VM | Yes, VM-only |
| Public real-provider signed route validation | Passed with synthetic payload |
| New calls attempted | No |
| Outbound-call called | No |
| Real provider payload received | No |
| Transcript/audio accessed | No |
| Provider egress | Disabled |
| Live calls | Disabled |

## Decision

The full workspace webhook resource exists in ElevenLabs, but agent delivery is constrained by the
staging agent override. Because the only enabled event is `call_initiation_failure`, this does not
validate successful post-call transcript delivery and does not authorize transcript QA, audio access,
provider egress, live calls, or pilot traffic.

## Next Gate

Before pilot traffic, approve durable event storage/rollback ownership and a separate controlled
pilot call gate. Transcript QA and audio access remain blocked by their own future approvals.

