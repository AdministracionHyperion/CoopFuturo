# Runbook: Internal Dry-Run Staging

This runbook is for a future staging environment only. It does not authorize
production use, live calls, provider egress, or migration apply from this repo.

## Preconditions

- CI is green.
- Offline staging dry-run rehearsal is green.
- Runtime readiness reports `dry_run_ready=true`.
- Runtime readiness reports `dispatch_ready=false`.
- Runtime readiness includes `live_dispatch_disabled`.
- Provider egress is disabled.
- Live dispatch is disabled.
- Payload uses synthetic safe references only.
- No real phone numbers or provider IDs are present.

## Offline Preflight

Before any future staging deployment, run the in-process rehearsal from the
repository root:

```text
python scripts/offline-staging-dry-run-rehearsal.py
```

Expected result:

- `OFFLINE_STAGING_DRY_RUN_REHEARSAL_PASSED`.
- readiness reports dry-run ready and dispatch blocked.
- dry-run returns `dry_run_accepted`.
- replay succeeds for same key plus same request.
- conflict is returned for same key plus changed request.
- dispatch remains `live_dispatch_disabled`.
- `provider_egress=false`.
- `would_call_provider=false`.
- `network_used=false`.
- `provider_used=false`.
- `db_used=false`.

This preflight is offline only. It does not authorize deployment, production,
provider egress, live calls, or DB migration apply.

## Readiness Check

Use the internal read-only readiness endpoint in staging:

```text
GET /internal/hyperion/readiness
```

Expected safe response fields:

```json
{
  "dry_run_ready": true,
  "dispatch_ready": false,
  "dispatch_blocked_reason": ["live_dispatch_disabled"],
  "provider_egress_enabled": false,
  "live_dispatch_enabled": false
}
```

## Synthetic Dry-Run Payload

Use only synthetic safe references:

```json
{
  "tenant_id": "tenant_sanitized",
  "source": "hyperion",
  "safe_contact_ref": "contact_ref_001",
  "consent": {"granted": true},
  "consent_ref": "consent_ref_001",
  "agent_ref": "alias:main-agent",
  "dynamic_variables": {"first_name": "Cliente"},
  "metadata": {"case_ref": "case_ref_001"}
}
```

The request must include an `Idempotency-Key` header with a synthetic value.
The canonical template is
`config/staging-templates/dry-run.safe-request.example.json`.

## Expected Dry-Run Result

- HTTP `202`.
- `status=dry_run_accepted`.
- `provider_egress=false`.
- `would_call_provider=false`.
- same key plus same request replays the same response.
- same key plus different request returns `409`.

## Rollback

- Disable internal endpoints or return to memory mode for dry-run-only staging.
- Keep live dispatch disabled.
- Keep provider egress disabled.
- Do not remove tests to bypass readiness failures.
- Do not apply or roll back production migrations from this repo.

See also:

- `docs/staging/OFFLINE_STAGING_DRY_RUN_REHEARSAL.md`
- `docs/staging/STAGING_DRY_RUN_VALIDATION.md`
- `docs/staging/STAGING_ROLLBACK_PLAN.md`
- `docs/staging/STAGING_OPERATIONAL_APPROVAL.md`
