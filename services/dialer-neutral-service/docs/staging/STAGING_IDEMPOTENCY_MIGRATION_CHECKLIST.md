# Staging Idempotency Migration Checklist

This checklist is for staging only and requires approval before any apply step.

## Review

- Review `docs/migrations/001_idempotency_keys.sql`.
- Confirm table name `dialer_idempotency_keys`.
- Confirm unique constraint on `(scope, idempotency_key)`.
- Confirm `request_hash` column exists.
- Confirm `response_json` column exists.
- Confirm `expires_at` column exists.
- Confirm `status` column exists.
- Confirm rollback path is documented.
- Confirm no production apply is planned.
- Confirm staging approval exists.
- Confirm backup is complete before apply.
- Confirm no database credentials are stored in docs.

## Verification Query

Use approved read-only verification in staging:

```sql
SELECT column_name, data_type
  FROM information_schema.columns
 WHERE table_name = 'dialer_idempotency_keys'
 ORDER BY ordinal_position;
```

Verify the unique constraint:

```sql
SELECT constraint_name
  FROM information_schema.table_constraints
 WHERE table_name = 'dialer_idempotency_keys'
   AND constraint_type = 'UNIQUE';
```

## Rollback

- Use the approved staging migration runner.
- Restore from staging backup only with approval.
- Keep internal endpoints dry-run-only until readiness is green again.
- Do not apply, roll back, or inspect production from this repo.
