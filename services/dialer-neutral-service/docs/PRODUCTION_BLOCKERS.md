# Production Blockers

The sanitized Dialer must not be treated as production-ready while any of these
blockers remain.

- Live dispatch is disabled.
- Provider egress is disabled.
- Postgres idempotency migration is not applied and approved.
- `PostgresIdempotencyStore` is not wired through approved runtime config.
- Secret manager or equivalent runtime references are not wired.
- Staging dry-run validation has not completed.
- No operational approval exists for production rollout.
- Production backup and rollback evidence is missing.
- Auth and webhook runtime references are not verified.
- Logs have not been verified as PII-safe in staging.
- H7 staging package is documentation-only and does not approve production.
- Live-call go/no-go remains NO-GO.

Production use must not proceed from this repository alone.
