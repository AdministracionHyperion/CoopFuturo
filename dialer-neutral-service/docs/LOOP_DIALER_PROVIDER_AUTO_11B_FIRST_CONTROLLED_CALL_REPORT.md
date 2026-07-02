# Dialer Provider AUTO-11B First Controlled Call Report

## Scope

PROVIDER-AUTO-11B was intended to execute exactly one controlled call using the already merged
first-call tooling. The required gates were received and exactly one controlled call was requested.

## Evidence

| Item | Result |
| --- | --- |
| Staging health before call | pass |
| Runtime refs private file | found |
| Agent-phone association | associated=true |
| Existing one-call guard before execution | not present |
| One-call guard after execution | present |
| Provider egress approval | received |
| First controlled call approval | received |
| Test number authorization confirmation | received |
| New ElevenLabs API key used | memory-only |
| Destination number stored | private `.local` only |
| First controlled call attempted | yes |
| Provider accepted request | yes |
| Provider response status class | 2xx |
| Conversation/call id stored | private `.local` only |
| Conversation id present | yes |
| SIP call id present | no |
| Outbound-call endpoint called exactly once | yes |
| Recording enabled | no |
| Webhook used | no, pending |
| Provider egress after run | false |
| Live calls general state | false |

## Validations

- Secret scan: pass.
- Prohibited file scan: pass.
- Dangerous pattern scan: pass.
- Unit and integration tests: pass.
- Offline staging rehearsal: pass with provider egress false and live calls false.
- Provider config rehearsal: pass with egress and live calls blocked.
- GCP Secret Manager rehearsal: pass with provider egress false and live calls false.

## Blocker

No blocker remains for the completed first controlled call result. Broader provider usage remains
blocked pending post-call review, webhook hardening, and a separate future approval loop.

