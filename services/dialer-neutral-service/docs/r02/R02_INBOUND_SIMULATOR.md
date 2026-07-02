# R02 Inbound Simulator

Status: implemented for synthetic payloads only.

Command:

```powershell
python scripts/r02-inbound-simulator.py
```

Expected marker:

```text
R02_INBOUND_SIMULATOR_PASSED
```

The simulator covers:

- Synthetic external inbound event routed to AI.
- Synthetic PBX event routed to PBX/handoff.
- Handoff target references without real numbers.
- Runtime invariants: provider egress false, live calls false, outbound-call false.

No real Twilio, PBX, SIP, ElevenLabs or carrier connection is used.

R02-CEDCO-AUTO-3 result: PASS. The simulator output was sanitized and contained no real phone
numbers, provider IDs or credentials.
