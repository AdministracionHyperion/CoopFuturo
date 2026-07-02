# PBX Handoff Policy

PBX handoff is allowed only as an approved routing decision, not as an active call action in this loop.

Decision reasons:
- User explicitly asks for human help.
- Agent confidence is low.
- Knowledge/calendar cannot resolve the request.
- Urgency or policy gate requires human review.
- PBX fallback is selected by operations.

Controls:
- No real target numbers in repo.
- No SIP credentials in repo.
- No PBX connection.
- No provider egress.
- No live calls.

Future activation requires approved PBX target references, runtime secret refs and a controlled call loop.
