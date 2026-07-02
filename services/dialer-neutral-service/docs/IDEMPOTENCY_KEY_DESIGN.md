# Idempotency Key Design

Purpose: prevent duplicate single-call dispatch when Hyperion retries or a
client times out.

Contract:

- Caller supplies one idempotency key per logical single-call request.
- Key is scoped by source, tenant and mode.
- Request payload is hashed canonically.
- `idempotency_key`, request timestamp and correlation/request IDs are excluded
  from the hash as transport metadata.
- Same scope/key/hash returns the existing record.
- Same scope/key with a different hash is a conflict.
- Expired keys may be claimed again; the new claim replaces the stale
  request hash and clears the previous response.

Statuses:

- `claimed`
- `completed`
- `failed`
- `expired`

Store interface:

- `claim_key(...)`
- `mark_completed(...)`
- `mark_failed(...)`
- `find_existing(...)`

Persistence:

- Proposed table: `dialer_idempotency_keys`.
- Unique constraint: `(scope, idempotency_key)`.
- SQL proposal only: `docs/migrations/001_idempotency_keys.sql`.
- Sanitized tests and local runtime use `InMemoryIdempotencyStore`.
- Production use requires applying the migration, wiring
  `PostgresIdempotencyStore`, staging validation and operational approval.
- Runtime readiness supports `IDEMPOTENCY_STORE_MODE=memory` and
  `IDEMPOTENCY_STORE_MODE=postgres`.
- Production readiness blocks memory idempotency for internal endpoints.
- Staging readiness allows memory idempotency only for dry-run-only operation.
- Postgres readiness requires an approved migration status and a safe config
  reference; it never requires a raw database URL in the repo.

Internal endpoint integration:

- `POST /internal/hyperion/calls/dry-run` claims and completes the key with a
  safe dry-run response.
- `POST /internal/hyperion/calls/dispatch` also claims and completes the key,
  but still returns the blocked `live_dispatch_disabled` response.
- Neither endpoint calls a provider or performs provider egress.
- `GET /internal/hyperion/readiness` reports static readiness gates without
  connecting to a database or provider.
