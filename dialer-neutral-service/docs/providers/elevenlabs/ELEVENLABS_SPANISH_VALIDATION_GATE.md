# ElevenLabs Spanish Validation Gate

## Current Gate

Spanish validation remains NO-GO until a separate one-call validation window is approved.

PROVIDER-AUTO-13 updated and verified the staging agent Spanish Colombia configuration without
making a call. The next step is one controlled Spanish validation call, not broader traffic.

## Required Before Spanish Validation Call

| Gate | Required State |
| --- | --- |
| Agent localization update | completed |
| Spanish language or Spanish prompt evidence | present in sanitized verification |
| First Spanish message evidence | present in sanitized verification |
| Recording | disabled |
| Webhook | pending or explicitly approved |
| Handoff | manual/pending |
| Provider egress | fresh approval required |
| Controlled call | fresh approval required |
| Test number authorization | fresh confirmation required |

## Exact Future Approvals

A later Spanish validation call window must receive fresh approvals equivalent to the first-call
gates. The completed PROVIDER-AUTO-11B call and the PROVIDER-AUTO-13 localization update do not
authorize another outbound-call request.

The validation call should also confirm whether the retained voice is acceptable for Spanish
Colombia. If not, a future no-call voice review/update gate is required.

## Prohibited

- Calling `/v1/convai/sip-trunk/outbound-call`.
- Any new call before a fresh call window.
- Batch calling or campaign start.
- Recording or transcript access.
- Public webhook activation without a separate hardening gate.
- Committing API keys, provider IDs, DDI values, destination numbers, or SIP credentials.
