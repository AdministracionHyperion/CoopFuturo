# ElevenLabs Compliance, Handoff, and Webhook Decisions

## PROVIDER-AUTO-10 Decision Package

This document records human first-call readiness decisions without exposing provider values and
without enabling provider egress or live calls.

| Gate | Decision |
| --- | --- |
| Recording/compliance | `APPROVE_NO_RECORDING_FIRST_CONTROLLED_CALL` |
| Handoff behavior | `APPROVE_MANUAL_HANDOFF_PENDING` |
| Webhook/auth | `APPROVE_WEBHOOK_PENDING_FOR_FIRST_CALL` |
| Provider egress | `KEEP_PROVIDER_EGRESS_NO_GO` |
| First controlled call | `PREPARE_FIRST_CALL_NEXT_LOOP` |

## Interpreted Readiness

| Item | State |
| --- | --- |
| Runtime refs | private `.local` only |
| Agent-phone association | associated=true |
| Recording for first controlled call | disabled |
| Handoff for first controlled call | manual/pending |
| Webhook for first controlled call | pending/not required for this package |
| Provider egress for calls | false |
| Live calls | false |
| First controlled call | not approved in this loop |

## Next Exact Approvals

PROVIDER-AUTO-11 must collect these exact phrases as separate operator approvals before any provider
egress or first-call action:

- `APPROVE_PROVIDER_EGRESS_FOR_FIRST_CONTROLLED_CALL`
- `APPROVE_FIRST_CONTROLLED_CALL`

Until those phrases are received, `/v1/convai/sip-trunk/outbound-call` remains prohibited.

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
