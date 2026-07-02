# Offline Staging Dry-Run Rehearsal

This rehearsal validates the internal Hyperion staging dry-run flow without a
live endpoint. It runs in process with FastAPI `TestClient`, so it does not open
a server, call a URL, connect to a database, touch a VM, or call a provider.

## Purpose

- Prove readiness response safety.
- Prove dry-run accepts the sanitized synthetic request template.
- Prove idempotency replay for same key plus same request.
- Prove idempotency conflict for same key plus changed request.
- Prove dispatch remains blocked with `live_dispatch_disabled`.
- Prove `provider_egress=false` and `would_call_provider=false`.

## Local Command

Run from the repository root:

```text
python scripts/offline-staging-dry-run-rehearsal.py
```

The wrapper imports `src/Dialer/tools/offline_staging_dry_run_rehearsal.py` and
uses `config/staging-templates/dry-run.safe-request.example.json`.

## Expected Safe Output

```text
OFFLINE_STAGING_DRY_RUN_REHEARSAL_PASSED
readiness: dry_run_ready=true dispatch_ready=false dispatch_blocked_reason=live_dispatch_disabled provider_egress_enabled=false live_dispatch_enabled=false
dry_run: status=dry_run_accepted provider_egress=false would_call_provider=false
replay: equivalent=true
conflict: status_code=409
dispatch: status=blocked reason=live_dispatch_disabled provider_egress=false would_call_provider=false
network_used=false
provider_used=false
db_used=false
```

The output intentionally avoids request payload dumps, secrets, provider
identifiers, transcript fields, audio fields, and raw customer data.

## What It Validates

- `GET /internal/hyperion/readiness` through an in-process test client.
- `POST /internal/hyperion/calls/dry-run` with synthetic safe data.
- replay behavior for an identical idempotent request.
- conflict behavior for a changed idempotent request.
- `POST /internal/hyperion/calls/dispatch` remains blocked.
- no provider egress flag is ever enabled.

## What It Does Not Validate

- staging infrastructure.
- VM access.
- network routing.
- secret manager wiring.
- external database connectivity.
- live provider sandbox credentials.
- real outbound calls.

Those checks belong to a future approved staging deployment phase. This
rehearsal is a CI-safe preflight only.

## Troubleshooting

- If readiness fails, inspect runtime readiness gate tests before changing
  configuration policy.
- If dry-run returns validation errors, compare the synthetic template with the
  internal contract schema.
- If replay or conflict fails, inspect the idempotency policy and store wiring.
- If dispatch returns anything other than blocked, stop the release path and
  restore the sanitized live dispatch blocker.
- Do not add secrets, `.env` files, real endpoints, DB credentials, provider
  credentials, or live payload data to debug this rehearsal.
