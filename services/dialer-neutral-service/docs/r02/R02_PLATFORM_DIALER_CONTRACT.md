# R02 Platform-Dialer Contract

The dialer exports sanitized contract models for platform integration:

- `R02InboundEventContract`
- `R02HandoffDecisionContract`
- `R02AppointmentIntentContract`
- `R02AgentToolEventContract`

Contract rules:

- Use hashed/redacted references only.
- Do not include destination numbers.
- Do not include provider IDs.
- Do not include raw payload, transcript or audio.
- Provider egress remains false.
- Live calls remain false.
- Outbound-call is not called.

The platform can use these contracts to map inbound events into scheduling intents, handoff
decisions and agent tool events.

Staging validation:

- Synthetic Twilio inbound maps to `inbound_to_ai`.
- Synthetic PBX inbound maps to `inbound_to_pbx`.
- Handoff decisions use safe target references only.
- Appointment intent contracts keep calendar lookup and appointment creation explicit.
- Agent tool event contracts keep provider egress and live calls false.
