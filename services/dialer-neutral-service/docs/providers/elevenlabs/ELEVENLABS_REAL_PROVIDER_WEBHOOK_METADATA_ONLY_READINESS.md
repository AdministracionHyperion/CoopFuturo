# ElevenLabs Real Provider Webhook Metadata-Only Readiness

## Current State

D02-AUTO-19 reviewed whether the real ElevenLabs provider webhook could be configured for private
metadata-only staging without public exposure. That result was NO-GO.

D02-AUTO-21A later exposed the public staging route for signed synthetic payloads, and D02-AUTO-22
connected the real provider webhook only for the staging agent's `call_initiation_failure` event.

## Readiness Summary

| Control | State |
| --- | --- |
| D02 Spanish controlled MVP | Validated |
| Private synthetic endpoint | Validated on VM loopback/internal |
| Public webhook | GO for staging route |
| Real provider webhook | GO for `call_initiation_failure` only |
| Provider API key used | Yes, memory only |
| Provider config attempted | Yes |
| Real provider payload accessed | No |
| Transcript/audio accessed | No |
| Provider egress for calls | False |
| Live calls | False |

## Capability Decision

Official provider documentation supports webhooks, but D02-AUTO-19 did not find a safe way to
configure a real metadata-only webhook to a private loopback/internal staging endpoint. Provider
callbacks require an endpoint reachable by ElevenLabs, and the reviewed API surface is workspace
webhooks rather than a proven agent-only staging toggle.

D02-AUTO-22 resolved this by using an agent-level override and enabling only
`call_initiation_failure`. Transcript and audio events remain disabled, so this is not a successful
post-call transcript webhook and it does not authorize transcript/audio handling.

## Actions Not Taken

- No provider payload was accessed.
- No transcript or audio was accessed.
- No Nginx, firewall, certbot, or DNS change was made.
- No outbound call was attempted.
- No provider egress or live dispatch was enabled.

## Blockers

- Durable provider webhook event storage is not selected.
- Transcript QA remains blocked.
- Audio access remains blocked.
- Pilot scope, allowed numbers, call count, operator, rate limits, and stop owner remain unapproved.

## Next Step

The next loop should decide whether to prepare durable metadata-only event handling and pilot
readiness without enabling transcript/audio or provider egress.

