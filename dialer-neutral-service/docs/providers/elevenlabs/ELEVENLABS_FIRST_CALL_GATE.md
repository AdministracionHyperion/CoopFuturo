# ElevenLabs First Call Gate

## Current Decision

First controlled call completed in PROVIDER-AUTO-11B.

PROVIDER-AUTO-9 proves that the imported phone number and staging agent are present and associated,
PROVIDER-AUTO-11 merged a guarded first-call script, and PROVIDER-AUTO-11B confirmed no prior
one-call guard existed before execution. The approved tooling then placed exactly one controlled
call and wrote private call metadata only under `.local`.

## Required Before First Controlled Call

- Recording and compliance policy approval.
- Webhook URL and authentication approval.
- Handoff behavior approval.
- Provider egress approval.
- First controlled call approval.
- Runtime secret handling review for agent and phone refs.
- Rollback and stop procedure for the controlled call window.

## Still Prohibited

- Calling `/v1/convai/sip-trunk/outbound-call` again.
- Provider egress for calls.
- Live calls.
- SIP register/auth outside the approved provider flow.
- Public firewall or Nginx changes.
- Committing provider runtime refs, API keys, DDI values, provider IDs, SIP usernames, or SIP
  passwords.

## PROVIDER-AUTO-9 Evidence

| Item | Result |
| --- | --- |
| Agent present | yes |
| Phone number present | yes |
| Agent-phone association | associated=true |
| Provider runtime refs private bundle | created |
| Provider egress for calls | false |
| Live calls | false |
| First call approval | not received |

## PROVIDER-AUTO-10 Decisions

| Item | Decision |
| --- | --- |
| Recording/compliance | no recording for first controlled call approved |
| Handoff behavior | manual/pending handoff approved |
| Webhook/auth | webhook pending for first controlled call approved |
| Provider egress | keep NO-GO |
| First controlled call | prepare next loop gate |

## Required Exact PROVIDER-AUTO-11 Approval Phrases

PROVIDER-AUTO-11 must still require separate exact operator approvals before any provider egress or
call path is opened:

- `APPROVE_PROVIDER_EGRESS_FOR_FIRST_CONTROLLED_CALL`
- `APPROVE_FIRST_CONTROLLED_CALL`
- `CONFIRM_TEST_NUMBER_AUTHORIZED`

Without all three phrases, `/v1/convai/sip-trunk/outbound-call` remains prohibited.

## PROVIDER-AUTO-11 Attempt Status

| Item | Result |
| --- | --- |
| First-call tooling | merged in dialer PR #29 |
| Provider egress approval | not received |
| First controlled call approval | not received |
| Test number authorization | not received |
| API key requested | no |
| Destination number requested | no |
| First controlled call attempted | no |
| Outbound-call endpoint called | no |
| Provider egress after run | false |
| Live calls | false |

## PROVIDER-AUTO-11B Attempt Status

| Item | Result |
| --- | --- |
| First-call tooling | already merged in dialer PR #29 |
| Runtime refs private file | found |
| Agent-phone association | associated=true |
| Existing one-call guard before execution | not present |
| One-call guard after execution | present |
| Provider egress approval | received |
| First controlled call approval | received |
| Test number authorization | received |
| API key used | memory-only |
| Destination number stored | private `.local` only |
| First controlled call attempted | yes |
| Provider accepted request | yes |
| Provider response status class | 2xx |
| Conversation id present | yes, private `.local` only |
| SIP call id present | no |
| Outbound-call endpoint called | exactly once |
| Provider egress after run | false |
| Live calls | false |

## Next Gate

Any future outbound-call, pilot, campaign, provider egress window, webhook exposure, or recording
change requires a new approval loop. The completed first controlled call does not authorize broader
traffic.

## PROVIDER-AUTO-14 Spanish Validation Gate

The Spanish validation controlled call was attempted exactly once after the exact approval gates were
received.

| Item | Result |
| --- | --- |
| Provider egress approval | received |
| Spanish validation call approval | received |
| Test number authorization | received |
| API key used | memory-only |
| Destination number stored | private `.local` only |
| Spanish validation call attempted | yes |
| Provider accepted request | yes |
| Provider response status class | 2xx |
| Conversation/call id stored | private `.local` only |
| Outbound-call endpoint called | exactly once |
| Human observation: call arrived | yes |
| Human observation: agent spoke Spanish | yes |
| Human observation: first message Spanish | yes |
| Human observation: tone acceptable | yes |
| Recording enabled | no |
| Webhook used | no |

The Spanish validation approval is now consumed. No prior call approval authorizes another
outbound-call request.

## PROVIDER-AUTO-12 Post-Call Gate

PROVIDER-AUTO-12 did not receive approval for read-only post-call status lookup, so no API key was
requested and no provider metadata endpoint was queried.

| Item | Result |
| --- | --- |
| New outbound call attempted | no |
| Transcript accessed | no |
| Audio accessed | no |
| Provider status | request accepted, post-call status pending |
| D02 controlled MVP closure | `REQUEST_ACCEPTED_STATUS_PENDING` |

Before any pilot or additional call window, the operator must either approve a metadata-only
post-call status lookup or explicitly accept the pending status as a pilot risk.
