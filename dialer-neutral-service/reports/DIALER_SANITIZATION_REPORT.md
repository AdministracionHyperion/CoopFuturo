# Dialer Sanitization Report

Fecha: 2026-06-27T07:42:49.077740+00:00

## Copied

- Sanitized Dialer API source: `src/Dialer`.
- Sanitized compose surface: `config/docker-compose.sanitized.yml`.
- Environment variable name template: `config/env.example`.
- Architecture and integration docs: `docs/`.
- Read-only audit report: `reports/DIALER_READONLY_AUDIT_REPORT.md`.
- Secret scan script: `scripts/secret-scan.py`.

## Excluded

- `.git/`
- `.env`, `.env.*`, `*.env`
- Python caches and test caches
- `node_modules`, virtualenvs, builds and coverage
- logs and temp folders
- uploads/media/storage/audio/transcripts/recordings
- backups and dumps
- DB files and dump formats
- audio/video files
- certificates and private keys
- credentials-like Google service account JSON files
- symlinks

## Sanitization Applied

- Redacted real-looking phone numbers and provider IDs in copied text files.
- Redacted fake literal test secrets in copied test files.
- Generated sanitized config from Compose without reading `.env`.

## Secret Scan

- Status: `SECRET_SCAN_PASSED`
- Command: `python3 scripts/secret-scan.py /tmp/hyperion-dialer-sanitized-export`

## Prohibited Files

- None found after cleanup.

## Residual Risks

- This is a static source snapshot; it was not executed.
- The source intentionally preserves architecture and security risks for review.
- The export is not deployable production material.
- Reviewers should rerun `scripts/secret-scan.py` before publishing or sharing.

No real `.env`, DB dump, raw log, audio, transcript, certificate, private key or provider credential was intentionally copied.

## DIALER 2 local validation note
- Removed one prohibited backup artifact by filename pattern from the local export and repo before commit: src/Dialer/adapters/primary/api/routes/auth.py.bak.20260514-033643. No contents were printed or retained.

## DIALER H1 hardening note
- Added sanitized P0 hardening baseline in source and docs only.
- No `.env`, secret, DB dump, raw log, audio, transcript, certificate or private key was added intentionally.
- New tests cover dry-run/no-provider-egress, dispatch blocked, idempotency, auth prod policy, webhook prod policy, outcome sanitization and PII-safe logging.

