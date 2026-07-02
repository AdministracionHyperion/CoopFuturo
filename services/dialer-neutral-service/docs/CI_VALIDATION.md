# CI Validation

The sanitized dialer snapshot uses GitHub Actions workflow
`.github/workflows/ci.yml` named `CI / Dialer Sanitized`.

## What CI Validates

- `python scripts/secret-scan.py`
- `python scripts/prohibited-file-scan.py`
- `python scripts/dangerous-pattern-scan.py`
- Full pytest suite from `src/Dialer`
- Focused hardening/API pytest subset from `src/Dialer`

The CI job installs only `src/Dialer/requirements-ci.txt`, a reduced test
dependency set that excludes GUI packages and production-only optional
integrations.

## What CI Does Not Do

- No VM access.
- No SSH.
- No deploy.
- No Docker services.
- No database service.
- No GitHub secrets.
- No live API keys.
- No calls to `/api/demo/call`.
- No calls to `/api/campaigns/{campaign_id}/start` against a live service.
- No ElevenLabs calls.
- No provider egress.

## Scanner Scope

`scripts/prohibited-file-scan.py` fails on forbidden artifacts such as `.env`,
private keys, certificates, DB dumps, logs, audio, transcripts, backups,
`node_modules`, and virtualenv directories.

`scripts/dangerous-pattern-scan.py` fails on real-looking secrets, provider
IDs, E.164 phone literals, private-key blocks, real audio URLs, and raw
transcript-like fixtures. It allows scanner rule definitions, redacted values,
docs that mention variable names without values, and the centralized test-only
fixture created for sanitized phone values.
