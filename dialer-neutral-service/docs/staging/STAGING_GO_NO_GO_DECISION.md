# Staging Go/No-Go Decision

This table is the staging decision template. Live calls remain NO-GO.

| Requirement | Status | Evidence | Owner | Decision |
| --- | --- | --- | --- | --- |
| CI green | Pending | CI run link | Engineering | Pending |
| Secret scan green | Pending | Scan output | Security | Pending |
| Prohibited file scan green | Pending | Scan output | Security | Pending |
| Dangerous pattern scan green | Pending | Scan output | Security | Pending |
| Full pytest green | Pending | Test output | Engineering | Pending |
| Offline staging dry-run rehearsal green | Pending | H8 rehearsal output | Engineering | Pending |
| Runtime readiness green for dry-run | Pending | Readiness response | Engineering | Pending |
| Idempotency migration reviewed | Pending | Review record | Engineering | Pending |
| Rollback owner assigned | Pending | Approval ticket | Operations | Pending |
| Monitoring owner assigned | Pending | Approval ticket | Operations | Pending |
| Provider egress disabled | Required | Readiness response | Security | NO-GO for live calls |
| Live dispatch disabled | Required | Readiness response | Security | NO-GO for live calls |
| Dry-run staging candidate | Future candidate | H8 rehearsal plus staging ticket | Product owner | Pending |

Final rule: live calls are NO-GO until a future approved release changes this
policy with sandbox provider evidence and explicit operational approval.

The H8 offline rehearsal can move only the dry-run staging path toward future
candidate status. It does not approve live calls, provider egress, production
use, DB migration apply, or VM deployment.
