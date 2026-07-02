# D02-AUTO-22 Real Provider Webhook Report

## Summary

D02-AUTO-22 completed the approved metadata-only provider webhook gate without calls. The loop
created one real ElevenLabs HMAC webhook and attached it through the staging agent override.

The active event set is limited to `call_initiation_failure`; transcript and audio events remain
disabled. The public Traefik route accepted a signed real-provider-mode synthetic payload and
returned sanitized metadata only.

## Evidence

| Control | Result |
| --- | --- |
| Approval received | Yes |
| API key used only in memory | Yes |
| Provider backup created | Yes, private `.local` only |
| Provider config attempted | Yes |
| Provider connected | Yes, staging agent override |
| Configured event | `call_initiation_failure` only |
| Transcript/audio events | Disabled |
| Webhook secret VM-only | Created |
| Public real-provider signed validation after gate | Passed |
| Real provider payload received | No |
| Transcript/audio accessed | No |
| New calls attempted | No |
| Outbound-call called | No |
| Provider egress | Disabled |
| Live calls | Disabled |

## Remaining Limits

This does not authorize pilot calls, provider egress, live calls, transcript QA, audio access, or
successful post-call transcript processing. A future pilot loop must define durable event storage,
rollback ownership, allowed numbers, rate limits, and a separate call approval gate.

