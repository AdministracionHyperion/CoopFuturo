# LOOP DIALER H16 Staging Postgres Idempotency Report

H16 wires the internal Hyperion idempotency store to Postgres when staging
runtime config explicitly requests it.

## Safety

- Memory remains the default store.
- Postgres mode requires `IDEMPOTENCY_STORE_MODE=postgres`.
- Postgres mode requires `IDEMPOTENCY_MIGRATION_STATUS=approved` or `applied`.
- Postgres mode requires a safe `DIALER_DB_CONFIG_REF`.
- Database passwords can be read from `DIALER_DB_PASSWORD_FILE` so values do not
  need to appear in compose files or repository files.
- Readiness responses do not expose DB refs, URLs, passwords, provider IDs, or
  provider credentials.
- Live dispatch remains blocked.
- Provider egress remains disabled.

## Validation

- Secret scan.
- Prohibited file scan.
- Dangerous pattern scan.
- Full pytest.
- Offline staging dry-run rehearsal.
- Provider config resolution rehearsal.
- GCP Secret Manager resolution rehearsal.

