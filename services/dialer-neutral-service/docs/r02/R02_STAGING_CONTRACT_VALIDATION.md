# R02 Staging Contract Validation

Status: PASS with synthetic payloads only.

Validated contracts:

- `R02InboundEventContract`
- `R02HandoffDecisionContract`
- `R02AppointmentIntentContract`
- `R02AgentToolEventContract`

Validation commands:

```powershell
python scripts/r02-inbound-simulator.py
```

Expected marker:

```text
R02_INBOUND_SIMULATOR_PASSED
```

Staging platform-to-dialer validation also passed with:

- provider egress: false;
- live calls: false;
- replay: pass;
- idempotency conflict: pass;
- dispatch blocked: pass.

No real Twilio, PBX, SIP, ElevenLabs provider mutation, outbound-call, campaign, transcript/audio or
phone number is used.
