# Idempotency Migration Readiness

Purpose: define the staging-only readiness path for the proposed
`dialer_idempotency_keys` table. This document is not an approval to run the
migration and does not contain database credentials.

## Proposed Table

The table is proposed in `docs/migrations/001_idempotency_keys.sql`:

- `id`
- `idempotency_key`
- `scope`
- `status`
- `request_hash`
- `response_json`
- `created_at`
- `updated_at`
- `expires_at`
- unique constraint on `(scope, idempotency_key)`

## Preflight

- Confirm CI is green on the staging candidate branch.
- Confirm `python scripts/secret-scan.py` passes.
- Confirm `python scripts/prohibited-file-scan.py` passes.
- Confirm `python scripts/dangerous-pattern-scan.py` passes.
- Confirm live dispatch remains disabled.
- Confirm provider egress remains disabled.
- Confirm `IDEMPOTENCY_STORE_MODE=postgres` is planned only with a config
  reference such as `DIALER_DB_CONFIG_REF`, never a raw connection string.
- Confirm `IDEMPOTENCY_MIGRATION_STATUS` is tracked operationally and is not
  set to `approved` until staging verification is complete.

## Backup

- Take an approved staging database backup before applying the migration.
- Record backup identifier in the change ticket.
- Do not store backup files in this repository.
- Do not copy database dumps to developer machines.

## Apply Steps For Staging

1. Review `docs/migrations/001_idempotency_keys.sql`.
2. Verify the target is the approved staging database.
3. Apply through the approved migration runner for staging.
4. Set operational migration status to `approved` only after verification.
5. Configure `IDEMPOTENCY_STORE_MODE=postgres` by reference.
6. Keep `DIALER_INTERNAL_ENDPOINTS_MODE=dry-run-only`.
7. Keep `DIALER_LIVE_DISPATCH_ENABLED=false`.
8. Keep `DIALER_PROVIDER_EGRESS_ENABLED=false`.

## Verification Query

Run an approved read-only verification query in staging after apply:

```sql
SELECT column_name, data_type
  FROM information_schema.columns
 WHERE table_name = 'dialer_idempotency_keys'
 ORDER BY ordinal_position;
```

Then verify the unique constraint exists:

```sql
SELECT constraint_name
  FROM information_schema.table_constraints
 WHERE table_name = 'dialer_idempotency_keys'
   AND constraint_type = 'UNIQUE';
```

## Rollback

- If the migration fails before traffic is routed, roll back through the
  approved migration runner.
- If the table exists but readiness reports `not_ready`, keep
  `IDEMPOTENCY_STORE_MODE=memory` for dry-run-only staging or disable internal
  endpoints.
- Restore from the staging backup only with operational approval.
- Do not attempt production rollback from this sanitized repo.

## Failure Modes

- Table missing: readiness reports migration not approved or idempotency not
  ready.
- Unique constraint missing: do not approve migration status.
- Config reference missing: readiness reports Postgres config reference blocker.
- Raw database URL used: reject the config and replace it with a reference.
- Live dispatch requested: sanitized readiness reports blocker and dispatch
  remains disabled.

## Production Rule

Do not apply this migration to production without explicit operational approval,
a reviewed rollout plan, a backup, and staging evidence. Production use also
requires `PostgresIdempotencyStore` wiring through approved runtime config.
