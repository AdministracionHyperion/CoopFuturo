# Staging Dry-Run Validation

This validation is for a future staging sandbox only. It must not call a
provider, dial a number, or enable live dispatch.

H8 adds an offline rehearsal that must pass before any future staging
deployment attempt:

```text
python scripts/offline-staging-dry-run-rehearsal.py
```

The rehearsal runs in process with a test client. It does not call a live
server, localhost service, VM, database, or provider. It is required preflight,
but it does not replace a future approved staging validation.

## Readiness

Call the internal read-only readiness endpoint:

```text
GET /internal/hyperion/readiness
```

Expected readiness:

- `dry_run_ready=true`;
- `dispatch_ready=false`;
- `dispatch_blocked_reason` includes `live_dispatch_disabled`;
- `provider_egress_enabled=false`;
- `live_dispatch_enabled=false`.

## Dry-Run Request

Call the internal dry-run endpoint only:

```text
POST /internal/hyperion/calls/dry-run
```

Required:

- `Idempotency-Key` header or body `idempotency_key`;
- `safe_contact_ref`;
- `consent.granted=true`;
- `consent_ref`;
- synthetic metadata only.

Forbidden:

- phone fields;
- provider agent identifiers;
- provider phone identifiers;
- transcript fields;
- audio fields;
- raw payload fields;
- secret or token fields.

## Idempotency Checks

- Same key plus same request replays the same response.
- Same key plus different request returns conflict.
- `provider_egress=false`.
- `would_call_provider=false`.
- No provider call occurs.
- Live dispatch remains blocked.

Use `config/staging-templates/dry-run.safe-request.example.json` as the safe
payload shape.

## Offline Rehearsal Expectations

The H8 rehearsal must demonstrate:

- readiness returns safe blocker state;
- dry-run returns `dry_run_accepted`;
- same idempotency key plus same request replays safely;
- same idempotency key plus changed request returns conflict;
- dispatch returns blocked with `live_dispatch_disabled`;
- `provider_egress=false`;
- `would_call_provider=false`;
- no network, DB, provider, VM, deploy, or live endpoint is used.

See `docs/staging/OFFLINE_STAGING_DRY_RUN_REHEARSAL.md`.
