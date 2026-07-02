# Internal Endpoints Runtime Gates

This document describes static runtime gates for sanitized internal Hyperion
endpoints. Gates are evaluated without DB pings, provider calls, VM access, or
secret reads.

## Dry-Run Gate

`POST /internal/hyperion/calls/dry-run` is ready only when:

- internal endpoints are enabled;
- idempotency policy is valid for the runtime;
- payload validation is available;
- provider egress is disabled;
- live dispatch is disabled.

## Dispatch Gate

`POST /internal/hyperion/calls/dispatch` remains blocked in this sanitized repo.
Readiness must report:

- `dispatch_ready=false`;
- `dispatch_blocked_reason` includes `live_dispatch_disabled`;
- `live_dispatch_enabled=false`.

## Provider Egress Gate

Provider egress is always effectively disabled in this repo. If
`DIALER_PROVIDER_EGRESS_ENABLED=true` is requested, readiness reports a blocker
and the effective `provider_egress_enabled` value remains false.

## Idempotency Gate

`IDEMPOTENCY_STORE_MODE` supports:

- `memory`;
- `postgres`.

Allowed use:

- test and development may use `memory`;
- staging may use `memory` only for dry-run-only mode;
- production may not use `memory`;
- production and future staging live dispatch require `postgres`.

## Migration Gate

`IDEMPOTENCY_MIGRATION_STATUS` must be `approved` or `applied` before Postgres
idempotency is considered migration-ready. Readiness does not apply migrations.

## Auth Gate

Protected internal routes remain behind the existing JWT dependency in the
FastAPI app. Runtime auth material must be supplied by approved references and
must not be committed.

## Webhook Signature Gate

Webhook signing policy remains separate from internal Hyperion endpoints.
Production webhook signature material must be supplied by approved references
and must not be committed.

## Staging Package

The H7 staging package extends these gates with dry-run-only deployment
planning, sanitized templates and go/no-go evidence under `docs/staging` and
`config/staging-templates`.
