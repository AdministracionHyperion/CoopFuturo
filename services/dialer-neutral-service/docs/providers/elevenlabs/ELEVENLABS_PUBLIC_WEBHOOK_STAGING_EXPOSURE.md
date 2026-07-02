# ElevenLabs Public Webhook Staging Exposure

## D02-AUTO-21A Result

Public staging exposure was enabled for the D02 post-call webhook route using Traefik public ingress.
The route is for synthetic signed payloads only.

No real provider webhook was connected. No ElevenLabs API key was used. No calls were made.

## D02-AUTO-22 Update

D02-AUTO-22 later connected real provider failure-event metadata only through the staging agent
override. This document remains the D02-AUTO-21A public exposure record; current webhook go/no-go is
tracked in `ELEVENLABS_WEBHOOK_NEXT_GO_NO_GO.md`.

## Runtime State

| Control | State |
| --- | --- |
| Ingress type | Traefik |
| Public route | Active for one dedicated webhook path |
| Real provider webhook | Connected later for failure-event metadata only |
| Provider egress | false |
| Live calls | false |
| Transcript QA | false |
| Audio capture | false |
| Raw payload persistence | false |
| Metadata-only mode | true |
| Root password rotation status | accepted_risk_by_operator |

The public route forwards only signed staging requests to the staging dialer endpoint. Provider
egress, live calls, transcript QA, audio capture, and raw payload persistence remain disabled.

## Validation Matrix

| Case | Result |
| --- | --- |
| GET on webhook route | Rejected |
| Wrong webhook path | Rejected, did not fall through to the public fallback |
| Unsigned POST | Rejected |
| Invalid signature | Rejected |
| Valid synthetic signed POST | Accepted |
| Same idempotency key and same payload | Replayed safely |
| Same event replay with new idempotency key | Rejected |
| Same idempotency key with different payload | Rejected |
| Transcript/audio/raw payload fixture | Stripped |
| PII/provider ID fixture | Stripped |
| Oversized body | Rejected by the route body-size control |

## Not Approved

- Successful post-call transcript delivery.
- Transcript/audio access.
- Calls, campaigns, batches, or retries.

