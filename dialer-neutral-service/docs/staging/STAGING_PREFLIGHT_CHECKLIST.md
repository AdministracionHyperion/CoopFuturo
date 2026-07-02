# Staging Preflight Checklist

Every item must be true before a future staging sandbox deployment.

- `main` is updated from `origin/main`.
- CI is green.
- `python scripts/secret-scan.py` passes.
- `python scripts/prohibited-file-scan.py` passes.
- `python scripts/dangerous-pattern-scan.py` passes.
- Full `python -m pytest` passes from `src/Dialer`.
- Readiness and internal endpoint tests pass.
- No real `.env` file exists.
- No secrets are committed.
- No database dump exists.
- No raw logs exist.
- No audio files exist.
- No transcript files exist.
- Idempotency migration is reviewed but not applied to production.
- Provider egress is disabled.
- Live dispatch is disabled.
- Internal endpoint mode is dry-run-only.
- Only synthetic safe payloads are used.
- Rollback plan is ready.

Stop if any item is false.
