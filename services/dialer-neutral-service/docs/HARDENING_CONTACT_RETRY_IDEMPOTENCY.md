# Contact Retry and Idempotency Contract

Risk: streaming `pending` contacts without an atomic claim can redial the same
contact after a crash, retry race or multiple dispatcher workers.

Required live-dispatch contract:

- Claim contact atomically before provider call.
- Move `pending` to `dispatching` or equivalent before provider egress.
- Increment attempts in the same DB statement.
- Never stream and dial a `pending` contact without a claim.
- Recover stale `dispatching` rows with a timeout-based reconciler.
- Mark terminal outcomes separately after webhook or failure handling.

Implemented baseline:

- `CampaignRepository.claim_contact_for_dispatch(...)` performs one atomic
  `UPDATE contacts ... WHERE status='pending' RETURNING id`.
- When a campaign scope is available, the claim is constrained by both
  `contact_id` and `campaign_id`.
- `CallDispatcher._dispatch_call(...)` calls the claim helper before DDI
  selection and before `provider.initiate_call(...)`.
- If the claim returns `False` or raises, the dispatcher logs a safe skip/error
  without clear phone values and does not invoke the provider.
- The claim moves `pending` to `dispatching` and increments `attempts` in the
  same statement. The current schema has no `updated_at` on `contacts`, so the
  claim writes `last_attempt_at=NOW()`.

Remaining follow-up:

- Stale `dispatching` recovery for crashed workers.
- Durable queue / distributed dispatcher coordination.
- Full Retry/DLQ wiring against contact states.
- Production migration apply and staging validation.
- Post-provider contact terminal-state reconciliation after webhooks/outcomes.
