# ElevenLabs Sandbox Validation Plan

This plan is for future validation only. Do not execute it during H10.

## Current Rule

- Do not configure ElevenLabs.
- Do not call ElevenLabs.
- Do not enable provider egress.
- Do not enable live calls.
- Do not use live SIP, Twilio, production calls, real phone numbers, or real
  customer data.
- Do not deploy or touch the VM.

## Prerequisites Before Any Future Sandbox Run

- CI green on the branch that introduces sandbox wiring.
- Secret scan green.
- Prohibited file scan green.
- Dangerous pattern scan green.
- Full pytest green.
- Provider mode still disabled until the approval record explicitly changes it.
- Provider egress still false until the approval record explicitly changes it.
- Live calls still false until the approval record explicitly changes it.
- Approved Secret Manager refs exist for sandbox only.
- H10 provider readiness gates pass in candidate mode.
- H11 SecretRef resolver boundary is reviewed.
- H12 synthetic provider config resolution rehearsal passes.
- H13 Secret Manager adapter contract is reviewed.
- H14 GCP Secret Manager skeleton is reviewed.
- H15 offline GCP Secret Manager rehearsal passes.
- Real Secret Manager resolution remains disabled until H16+ implementation and
  approval.
- Webhook signature validation is implemented and tested.
- Rollback owner assigned.
- Monitoring owner assigned.
- Security, Operations, and Product approvals recorded.

## Validation Sequence

1. Run local and CI dry-run first.
2. Confirm readiness endpoint reports provider egress false.
3. Confirm readiness endpoint reports live calls false.
4. Use sandbox provider resources only after future H13 approval.
5. Use synthetic contacts only.
6. Confirm no production calls are possible.
7. Confirm no real customer data is used.
8. Confirm webhook events are signature-validated and sanitized.
9. Confirm rollback and kill switch are documented and tested.

## Expected Evidence

- CI run link.
- Dry-run output showing no provider egress.
- Readiness response showing provider mode and egress state.
- Readiness response showing live calls false.
- Webhook signature test output.
- Sanitizer test output.
- SecretRef resolver boundary and synthetic resolution rehearsal output.
- Sandbox-only approval record.
- Monitoring dashboard or alert evidence.
- Rollback rehearsal evidence.

## Non-Goals

- No production validation.
- No live calls.
- No real customer data.
- No provider egress before explicit approval.
- No sandbox provider egress during H10/H11/H12/H13/H14/H15.
- No VM action.
- No deploy.
