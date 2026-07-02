# ElevenLabs Transfer-To-Number Handoff

R02 models handoff policy for future `transfer_to_number`, but does not activate it.

Current state:
- Handoff to human/PBX is represented as policy and routing intent.
- `transfer_to_number` remains disabled.
- No provider mutation.
- No provider egress.
- No live calls.

Allowed future flow:
1. Agent classifies request as human/urgent/low-confidence.
2. Platform selects an approved human/PBX target reference.
3. Dialer validates transfer policy and safety gates.
4. Provider mutation/call behavior requires a separate approval loop.

Blocked in this loop:
- Real phone targets.
- Real provider transfer.
- Real SIP/PBX call.
- Transcript/audio access.
