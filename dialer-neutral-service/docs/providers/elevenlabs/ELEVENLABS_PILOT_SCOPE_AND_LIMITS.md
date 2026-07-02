# ElevenLabs Pilot Scope And Limits

## Current Decision

Pilot is not approved. D02-AUTO-15 defines the future scope only.

## Initial Pilot Proposal

- Maximum calls: 3 controlled calls for the first pilot window.
- Allowed numbers: explicitly approved test numbers only.
- Customer campaign: prohibited.
- Batch calling: prohibited.
- Recording: disabled by default.
- Public webhook: disabled by default.
- Transcript QA: disabled unless `APPROVE_TRANSCRIPT_QA_FOR_CONTROLLED_PILOT` is received.
- Audio capture: disabled unless `APPROVE_AUDIO_CAPTURE_FOR_CONTROLLED_PILOT` is received.
- Public webhook: still disabled until synthetic auth/replay/idempotency rehearsal is promoted by a
  separate private webhook staging approval.
- Public webhook blueprint: D02-AUTO-20 defines templates and guards only; it does not approve public
  exposure or real provider callbacks.

## Rate Limits

- One call at a time.
- Manual confirmation before every call.
- No automatic retry.
- Minimum five-minute pause between controlled calls unless a future pilot gate changes this.
- Immediate stop if any call reaches an unintended recipient or the agent behavior diverges from the
  approved Spanish script.

## Required Future Approval

A pilot loop must define an exact approval phrase before any pilot call. Suggested phrase:

`APPROVE_D02_CONTROLLED_PILOT_WINDOW`

That approval must include number list handling, call count, time window, operator, stop owner, and
rollback owner.

Any webhook pilot prerequisite must first pass private synthetic webhook staging. D02-AUTO-16 proved
the domain rehearsal, and D02-AUTO-17 adds the private endpoint contract. Neither loop approves a
public webhook, real provider callbacks, or pilot calls.

Public staging exposure requires `APPROVE_PUBLIC_WEBHOOK_STAGING_EXPOSURE` in a separate loop.
Real provider metadata-only webhook configuration requires `APPROVE_REAL_PROVIDER_WEBHOOK_METADATA_ONLY`
after public exposure is approved.

D02-AUTO-22 received that approval and connected a real provider webhook only for the staging
agent's `call_initiation_failure` event. Pilot planning may treat failure-event metadata callbacks
as staged, but must not treat that as approval for calls, transcript QA, audio access, successful
post-call transcript delivery, or customer traffic.

D02-AUTO-23 added durable metadata-only storage for that failure event. Pilot planning may now treat
failure-event persistence, idempotency, replay/conflict handling, sanitizer, and audit records as
validated with synthetic payloads. It still must not treat this as approval for calls, customer
traffic, transcript QA, audio access, raw payload persistence, campaigns, batch calls, or automatic
retries.
