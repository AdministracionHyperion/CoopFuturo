# ElevenLabs Provider Next Go/No-Go

## Current Decision

PROVIDER-AUTO-11B executed exactly one controlled first call using the already merged first-call
tooling after the required exact phrases were received.

PROVIDER-AUTO-12 reviewed the result without new calls. NO-GO remains in effect for further phone
import, phone update, provider egress for calls, SIP registration outside the ElevenLabs import flow,
and live calls.

## PROVIDER-AUTO-7 State

| Gate | State |
| --- | --- |
| Staging agent | created |
| Selected DDI import schema | confirmed |
| Selected DDI import | attempted once |
| Selected DDI imported | no |
| Agent association | not completed because import failed |
| New account verification | agents=1, phone_numbers=0 |
| Current blocker | `conflict_or_already_exists` |

## PROVIDER-AUTO-8 State

| Gate | State |
| --- | --- |
| Diagnostic approval | received |
| Old selected DDI binding | found |
| Old selected DDI unique match | yes |
| Release/delete/unbind schema | confirmed |
| Release approval | received |
| Old selected DDI release | succeeded |
| Old account mutation scope | single selected DDI only |
| Import retry approval | received |
| Selected DDI import retry | succeeded |
| New phone number ID | stored private `.local` only |
| New account verification | agents=1, phone_numbers=1 |
| Current blocker | none for binding/import |

## PROVIDER-AUTO-9 State

| Gate | State |
| --- | --- |
| Selected DDI private file | found |
| Agent private file | found |
| Phone import private file | found |
| New account read-only verification | agents=1, phone_numbers=1 |
| Agent present | yes |
| Phone number present | yes |
| Agent-phone association | associated=true |
| Runtime refs private bundle | created |
| Runtime refs committed | no |
| Provider egress for calls | false |
| Live calls | false |
| Current blocker | none for post-import readiness |

## PROVIDER-AUTO-10 State

| Gate | State |
| --- | --- |
| Runtime refs private file | found |
| Agent-phone association | associated=true |
| Recording/compliance decision | no recording approved for first controlled call |
| Handoff decision | manual/pending handoff approved |
| Webhook/auth decision | webhook pending for first controlled call approved |
| Provider egress decision | keep NO-GO |
| First controlled call decision | prepare next loop |
| Provider egress for calls | false |
| Live calls | false |
| Current blocker | provider egress and first-call approvals not yet received |

## PROVIDER-AUTO-11 State

| Gate | State |
| --- | --- |
| First-call tooling | created and merged in dialer PR #29 |
| Provider egress approval | not received |
| First controlled call approval | not received |
| Test number authorization confirmation | not received |
| New ElevenLabs API key used | no |
| Destination test number collected | no |
| First controlled call attempted | no |
| Outbound-call endpoint called | no |
| Provider request accepted | no request sent |
| Conversation/call id stored | no |
| Provider egress after run | false |
| Live calls | false |
| Current blocker | exact approvals and authorized test number not yet received |

## PROVIDER-AUTO-11B State

| Gate | State |
| --- | --- |
| First-call tooling | already present from dialer PR #29 |
| Runtime refs private file | found |
| Agent-phone association | associated=true |
| Existing one-call guard before execution | not present |
| One-call guard after execution | present |
| Provider egress approval | received |
| First controlled call approval | received |
| Test number authorization confirmation | received |
| New ElevenLabs API key used | memory-only |
| Destination test number collected | yes, private `.local` only |
| First controlled call attempted | yes |
| Outbound-call endpoint called | exactly once |
| Provider request accepted | yes |
| Provider response status class | 2xx |
| Conversation/call id stored | yes, private `.local` only |
| SIP call id present | no |
| Provider egress after run | false |
| Live calls | false |
| Current blocker | none for first controlled call result |

## PROVIDER-AUTO-12 State

| Gate | State |
| --- | --- |
| Private first-call file | found |
| Conversation/call metadata | present privately only |
| Read-only post-call status lookup approval | not received |
| New ElevenLabs API key used | no |
| New outbound call attempted | no |
| Transcript accessed | no |
| Audio accessed | no |
| Provider status | request accepted, post-call status pending |
| D02 controlled MVP closure | `REQUEST_ACCEPTED_STATUS_PENDING` |
| Provider egress final state | false |
| Live calls final state | false |
| Current blocker | approved metadata lookup or explicit pilot decision is still required |

## PROVIDER-AUTO-13 State

| Gate | State |
| --- | --- |
| Human first-call observation | call entered, agent spoke English |
| Runtime refs private file | found |
| Agent private file | found |
| Agent update schema | confirmed |
| No-call localization tooling | merged in dialer PR #35 |
| Localization approval phrase | received |
| New ElevenLabs API key used | memory-only |
| Agent backup created | yes, private `.local` only |
| Agent localization update attempted | yes |
| Provider response status class | 2xx |
| Spanish configured | true |
| First message Spanish configured | true |
| Instructions Spanish configured | true |
| Existing voice | retained, review required in validation call |
| New outbound call attempted | no |
| Provider egress final state | false |
| Live calls final state | false |
| Current blocker | Spanish validation call approval required |

## PROVIDER-AUTO-14 State

The Spanish validation controlled call was attempted exactly once after the exact egress, call, and
test-number authorization phrases were received. The provider accepted the request with a 2xx status
class and the operator confirmed that the call arrived and the agent spoke Spanish.

| Gate | State |
| --- | --- |
| Runtime refs private file | found |
| Agent-phone association | associated=true |
| Spanish localization evidence | found |
| Provider egress approval | received |
| Spanish validation call approval | received |
| Test number authorization confirmation | received |
| New ElevenLabs API key used | memory-only |
| Destination test number collected | yes, private `.local` only |
| Spanish validation call attempted | yes |
| Outbound-call endpoint called | exactly once |
| Provider request sent | yes |
| Provider accepted request | yes |
| Provider response status class | 2xx |
| Conversation/call id stored | yes, private `.local` only |
| Human observation: call arrived | yes |
| Human observation: agent spoke Spanish | yes |
| Human observation: first message Spanish | yes |
| Human observation: tone acceptable | yes |
| Transcript accessed | no |
| Audio accessed | no |
| Recording enabled | no |
| Webhook used | no |
| Provider egress final state | false |
| Live calls final state | false |
| Current blocker | none for controlled Spanish validation call |

## Prohibited Until Separate Approval

- Deleting or releasing any additional old-account phone resource.
- Mutating the old ElevenLabs account again.
- Retrying phone import or updating phone resources.
- Calling `/v1/convai/sip-trunk/outbound-call` again.
- Provider egress for calls.
- Live calls.

## Required Human Decisions

- Post-call review and webhook hardening before any broader provider operation.
- Approved read-only post-call status lookup, or a documented decision to proceed without it.
- New exact approval for any future outbound-call request.
- Pilot scope and rate-limit approval before any campaign-adjacent work.
