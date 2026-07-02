# ElevenLabs Go/No-Go Checklist

This is the H9 decision state. It does not approve provider setup, egress, live
calls, production use, VM changes, deploys, or real customer data.

| Scope | Current decision | Reason |
| --- | --- | --- |
| Local dry-run | Candidate | Existing dry-run path is designed to stay offline and provider-free |
| Offline staging rehearsal | Candidate | H8 rehearsal validates no network, DB, VM, deploy, or provider use |
| Secure account inventory | Candidate | H9 records names and refs only |
| Provider readiness gates | Candidate | H10 blocks mode, egress and live calls by default |
| Sandbox provider egress | Future no-go | Requires security, operations, and product approval |
| Live calls | No-go | Not approved and outside H10 scope |
| Production | No-go | Not approved and outside H10 scope |

## Required Before Future Sandbox Candidate

- Secret Manager refs exist for sandbox only.
- Provider readiness reports `sandbox_ready=true` only as a candidate state.
- Provider egress still reports `false`.
- Live calls still report `false`.
- Webhook signature validation is implemented and tested.
- Replay protection design exists.
- Provider egress approval is recorded.
- Kill switch and rollback path are tested.
- Monitoring is ready.
- No real customer data is used.
- Dry-run evidence is current.

## Final H9 Rule

H9 prepares inventory and readiness checklists only. It does not configure
ElevenLabs, call ElevenLabs, enable provider egress, create real `.env` files,
or store real secrets or provider IDs.

H10 adds readiness and provider gates only. It still does not configure
ElevenLabs, call ElevenLabs, enable provider egress, enable live calls, touch a
VM, deploy, or use real customer data.
