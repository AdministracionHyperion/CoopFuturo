# LOOP Dialer H6 Runtime Readiness Report

## Scope

H6 adds runtime readiness gates for internal Hyperion endpoints without enabling
live dispatch, provider egress, external database access, VM access, or deploys.

## Config Gates

Implemented config-only readiness for:

- `DIALER_RUNTIME_ENV`;
- `IDEMPOTENCY_STORE_MODE`;
- `IDEMPOTENCY_MIGRATION_STATUS`;
- `DIALER_INTERNAL_ENDPOINTS_MODE`;
- `DIALER_INTERNAL_ENDPOINTS_DRY_RUN_ONLY`;
- `DIALER_LIVE_DISPATCH_ENABLED`;
- `DIALER_PROVIDER_EGRESS_ENABLED`;
- `DIALER_DB_CONFIG_REF`.

The readiness response does not echo config reference values.

## Readiness Model

`InternalEndpointReadiness` reports:

- env;
- idempotency store mode;
- idempotency readiness;
- migration readiness;
- dry-run readiness;
- dispatch readiness;
- dispatch blocked reason;
- effective provider egress;
- effective live dispatch;
- warnings;
- blockers.

## Blockers

The sanitized repo reports blockers when:

- production uses memory idempotency;
- staging memory is requested outside dry-run-only mode;
- Postgres idempotency lacks a safe config reference;
- Postgres idempotency migration is not approved;
- live dispatch is requested;
- provider egress is requested.

Dispatch readiness remains false and includes `live_dispatch_disabled`.

## Tests

Tests cover:

- memory idempotency allowed in test and development;
- staging memory allowed only for dry-run-only mode;
- production memory blocked;
- Postgres without approved migration blocked;
- provider egress requests blocked;
- live dispatch requests blocked;
- readiness endpoint safe response;
- readiness response does not expose config reference values;
- dispatch remains blocked;
- dry-run idempotency replay and conflict behavior remains intact.

## Safety

- No VM.
- No SSH.
- No deploy.
- No live calls.
- No provider egress.
- No ElevenLabs call.
- No secrets.
- No `.env`.
- No real numbers.
- No production database migration applied.

## Recommended H7

H7 should wire `PostgresIdempotencyStore` behind an approved staging runtime
configuration path and validate it with synthetic dry-run traffic only after the
staging migration is approved.
