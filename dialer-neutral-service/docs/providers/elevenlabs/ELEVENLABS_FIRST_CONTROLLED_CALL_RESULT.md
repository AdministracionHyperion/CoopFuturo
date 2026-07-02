# ElevenLabs First Controlled Call Result

## PROVIDER-AUTO-11 Result

The first controlled call window did not open because the required exact human approval phrases were
not received in this run.

| Item | Result |
| --- | --- |
| Provider egress approval | not received |
| First controlled call approval | not received |
| Test number authorization confirmation | not received |
| New ElevenLabs API key requested | no |
| Destination test number requested | no |
| First-call tooling | created and merged in dialer PR #29 |
| First controlled call attempted | no |
| Provider request accepted | no request sent |
| Outbound-call endpoint called | no |
| Provider egress after run | disabled |
| Live calls general state | disabled |
| Recording enabled | no |
| Webhook used | no, pending |

## PROVIDER-AUTO-11B Result

PROVIDER-AUTO-11B received the final approval gates and executed exactly one controlled first call
through the approved tooling.

| Item | Result |
| --- | --- |
| Provider egress approval | received |
| First controlled call approval | received |
| Test number authorization confirmation | received |
| Runtime refs private file | found |
| Agent-phone association | associated=true |
| Existing one-call guard before execution | not present |
| One-call guard after execution | present |
| New ElevenLabs API key used | memory-only |
| Destination test number stored | private `.local` only |
| First controlled call attempted | yes |
| Provider request accepted | yes |
| Provider response status class | 2xx |
| Conversation id present | yes, private `.local` only |
| SIP call id present | no |
| Outbound-call endpoint called | exactly once |
| Provider egress after run | disabled |
| Live calls general state | disabled |
| Recording enabled | no |
| Webhook used | no, pending |

## Private Material

No API key, destination number, conversation id, SIP call id, DDI value, agent id, phone number id,
SIP username, or SIP password was written to the repository.

The existing provider runtime refs remain private under `.local` and are ignored by git.

## Safety Outcome

- Exactly one controlled call was requested.
- No campaign was started.
- No provider egress was enabled in the application configuration.
- No live calls were enabled.
- No retry occurred.
- No webhook or recording path was used.

## Current Blocker

No blocker remains for the completed first controlled call result. Any future provider call remains
blocked until a new explicit approval window is opened.

Future broader provider work still requires separate approvals for:

- Post-call review and webhook hardening.
- Recording/compliance decision for any future recorded flow.
- Pilot scope, destination policy, and rate limits.
- Provider egress beyond a single controlled call.

## PROVIDER-AUTO-12 Post-Call Review

PROVIDER-AUTO-12 performed a no-new-call review of the PROVIDER-AUTO-11B result. The private
first-call file and provider runtime refs were present under ignored `.local` storage.

| Item | Result |
| --- | --- |
| New outbound call attempted | no |
| Read-only status lookup approval | not received |
| New ElevenLabs API key requested | no |
| Transcript accessed | no |
| Audio accessed | no |
| Provider status | request accepted, post-call status pending |
| D02 closure state | `REQUEST_ACCEPTED_STATUS_PENDING` |
| Provider egress final state | false |
| Live calls final state | false |

The first controlled call request acceptance remains validated, but answered state, completion
state, and duration remain pending until a separately approved read-only metadata lookup is
performed without transcript or audio access.

## PROVIDER-AUTO-13 Language Observation

The human receiver reported that the first controlled call entered, but the staging agent spoke in
English. PROVIDER-AUTO-13 prepared a Spanish Colombia localization path without making a new call.

| Item | Result |
| --- | --- |
| Human observation | call entered, agent spoke English |
| Agent update schema | confirmed |
| No-call localization tooling | merged in dialer PR #35 |
| Localization approval phrase | not received |
| Agent localization update attempted | no |
| New outbound call attempted | no |

Spanish validation remains blocked until the agent update is approved and verified, followed by a
separate controlled Spanish validation call gate.

## PROVIDER-AUTO-13 Localization Completion

The approval phrase was received after the initial NO-GO evidence. The staging agent was then updated
and verified without a new call.

| Item | Result |
| --- | --- |
| Agent localization update attempted | yes |
| Provider response status class | 2xx |
| Spanish configured | true |
| First message Spanish configured | true |
| Instructions Spanish configured | true |
| New outbound call attempted | no |
| Outbound-call endpoint called | no |

The next call-related action remains a separate Spanish validation call gate.

