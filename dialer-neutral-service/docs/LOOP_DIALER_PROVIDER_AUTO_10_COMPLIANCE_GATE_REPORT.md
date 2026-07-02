# PROVIDER-AUTO-10 Compliance Gate Report

PROVIDER-AUTO-10 captured the compliance, handoff, webhook, provider-egress, and first-call readiness
decisions without calls.

## Result

| Item | Result |
| --- | --- |
| Root password rotation attempted | no |
| SSH key verified | yes |
| Staging health before compliance gate | healthy, provider egress=false, live_calls=false |
| Runtime refs private file found | yes |
| Agent private file found | yes |
| Phone import private file found | yes |
| Agent-phone association | associated=true |
| Recording decision | `APPROVE_NO_RECORDING_FIRST_CONTROLLED_CALL` |
| Handoff decision | `APPROVE_MANUAL_HANDOFF_PENDING` |
| Webhook decision | `APPROVE_WEBHOOK_PENDING_FOR_FIRST_CALL` |
| Provider egress decision | `KEEP_PROVIDER_EGRESS_NO_GO` |
| First controlled call decision | `PREPARE_FIRST_CALL_NEXT_LOOP` |
| Provider egress for calls | false |
| Live calls | false |
| Blockers | provider egress and first-call approvals remain required |

## Required PROVIDER-AUTO-11 Phrases

- `APPROVE_PROVIDER_EGRESS_FOR_FIRST_CONTROLLED_CALL`
- `APPROVE_FIRST_CONTROLLED_CALL`

## Safety

- Outbound-call endpoint called: no.
- Provider egress for calls: no.
- Live calls: no.
- SIP register/auth attempted outside ElevenLabs import: no.
- Phone numbers exposed in repo: no.
- Provider IDs exposed in repo: no.
- API keys committed: no.
- SIP password exposed: no.
- Real `.env` created: no.
