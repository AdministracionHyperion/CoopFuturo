# LOOP Dialer H4 Atomic Claim Report

## Summary

H4 wires the existing contact-claim baseline into the campaign dispatcher so a
contact must be atomically claimed before DDI selection or provider invocation.

Implemented:

- `CallDispatcher._dispatch_call(...)` now calls
  `claim_contact_for_dispatch(...)` before rotator/provider egress.
- `Container.build_dispatcher(...)` injects `CampaignRepository` as the contact
  claim repository.
- `CampaignRepository.claim_contact_for_dispatch(...)` supports campaign-scoped
  atomic claims with `UPDATE contacts ... WHERE id = ... AND campaign_id = ...
  AND status = ... RETURNING id`.
- `Contact` carries `campaign_id` when parsed or streamed so claim scoping is
  preserved.

## Dispatcher Behavior

When claim passes:

- Contact status moves from `pending` to `dispatching`.
- `attempts` increments in the same SQL statement.
- `last_attempt_at` is set with `NOW()`.
- Dispatcher continues to DDI selection and then provider call.
- Existing call persistence and provider failure handling remain in place.

When claim fails:

- Provider is not invoked.
- DDI selection is not invoked.
- No call row is buffered for that skipped contact.
- Log message includes contact/campaign identifiers only, not clear phone.

When claim raises:

- Dispatcher fails closed before provider egress.
- Provider is not invoked.
- Failure is counted in dispatcher stats.
- Error text is passed through the existing sanitizer.

Compliance/DNC:

- The normal consumer still runs compliance and DNC checks before dispatch.
- Compliance/DNC skips do not claim contacts and do not invoke provider.

## Not Done

- No VM access.
- No SSH.
- No deploy.
- No live calls.
- No `/api/demo/call` invocation.
- No `/api/campaigns/{campaign_id}/start` invocation against a live server.
- No ElevenLabs call.
- No provider egress.
- No production DB migration applied.
- No `.env`, secrets, real provider ids, real phone ids, audio, transcripts, or
  certificates added.

## Remaining Follow-Up

- Stale `dispatching` recovery after worker crash or timeout.
- Durable queue / distributed dispatcher coordination.
- Full Retry/DLQ wiring against contact state transitions.
- Production migration apply, if required by the real environment.
- Staging validation with fake/sandbox provider wiring before any production
  rollout.

## Validation

Local validation for this branch uses:

- Secret scan.
- Prohibited file scan.
- Dangerous pattern scan.
- Full pytest from `src/Dialer`.
- Focused dispatcher/repository/load tests.
- `git diff --check`.

No validation step requires VM, SSH, secrets, live endpoints, or provider egress.
