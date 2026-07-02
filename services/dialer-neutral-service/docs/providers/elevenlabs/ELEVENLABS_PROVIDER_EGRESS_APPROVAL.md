# ElevenLabs Provider Egress Approval

Provider egress remains false until a future approved change explicitly enables
it. This document is a checklist, not an approval.

## Required Approvals

| Approval | Required evidence | Current status |
| --- | --- | --- |
| Security approval | Secret Manager refs, webhook signature tests, sanitizer tests, no-secret scan evidence | Not approved |
| Operations approval | rollback owner, monitoring owner, kill switch, incident path | Not approved |
| Product approval | sandbox scope, allowed test contacts, customer impact review | Not approved |

## Pre-Egress Technical Gates

- `ELEVENLABS_PROVIDER_MODE` must remain `disabled` until approval.
- `ELEVENLABS_PROVIDER_EGRESS_ENABLED` must remain `false` until approval.
- `ELEVENLABS_LIVE_CALLS_ENABLED` must remain `false` until approval.
- Runtime readiness must block dispatch while egress is false.
- Live dispatch must remain disabled.
- H10 provider gate must block before invoking the provider adapter.
- Webhook signature validation must reject missing and invalid signatures.
- Replay protection must be designed before production consideration.
- Sanitizer must prevent raw payload persistence.
- No real phone numbers or customer data may be used in sandbox evidence.

## Rollback Requirements

- Document the kill switch owner.
- Document the revert path for provider egress config.
- Confirm provider mode can return to disabled without deploy-time ambiguity.
- Confirm monitoring detects failed provider calls and signature failures.
- Confirm dispatch remains blocked after rollback.

## Monitoring Requirements

- Provider call attempt counter.
- Provider failure counter.
- Provider gate blocker counter.
- Webhook missing-signature counter.
- Webhook invalid-signature counter.
- Sanitizer rejection counter.
- Kill switch state visibility.

## Current Decision

Provider egress is still false. The project remains no-go for sandbox provider
egress, live calls, and production until the required approvals and evidence
exist.

Having an ElevenLabs account does not approve egress. Future H13 work must
produce a separate approval record before any sandbox provider egress.
