# Twilio Inbound Readiness

R02 prepares a Twilio inbound boundary without connecting Twilio real.

Implemented:
- Synthetic Twilio inbound payload model.
- HMAC signature validation with TEST_ONLY signing material.
- Replay guard.
- Idempotency conflict handling.
- PII/provider reference sanitization.
- Routing classifications: `inbound_to_ai`, `inbound_to_human`, `inbound_to_pbx`, `missed_call`, `invalid`.

Not enabled:
- Twilio credentials.
- Twilio webhook URL registration.
- Calls.
- Provider egress.
- Live dispatch.
- Transcript/audio.

Future activation requires a separate approval loop and secret references.
