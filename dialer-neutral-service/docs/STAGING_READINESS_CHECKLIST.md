# Staging Readiness Checklist

Use this checklist before any staging dry-run validation of internal Hyperion
endpoints.

- CI is green for the candidate branch.
- `python scripts/secret-scan.py` passes.
- `python scripts/prohibited-file-scan.py` passes.
- `python scripts/dangerous-pattern-scan.py` passes.
- Live dispatch is disabled.
- Provider egress is disabled.
- Internal endpoint mode is dry-run-only.
- Idempotency key is mandatory.
- Idempotency migration has been reviewed.
- Postgres idempotency is used only after migration readiness is approved.
- Auth config is supplied by approved runtime references.
- Webhook signature config is supplied by approved runtime references.
- Rollback plan is prepared.
- Logs are PII-safe.
- Synthetic payloads contain no real numbers.
- No provider IDs are used.
- No production database migration is applied from this repo.
- `docs/staging/STAGING_PREFLIGHT_CHECKLIST.md` is completed.
- `docs/staging/STAGING_GO_NO_GO_DECISION.md` records dry-run-only approval.
- `config/staging-templates` examples remain sanitized.

Staging is not ready if any checklist item is false.
