# Loop Dialer H1.2 CI Report

Branch: `hardening/p0-dialer-safety-baseline`

PR: `#1 Dialer: P0 hardening baseline`

## Implemented

- Added GitHub Actions workflow `CI / Dialer Sanitized`.
- Added `verify-sanitized` job with read-only repository permissions.
- Added CI dependency file `src/Dialer/requirements-ci.txt`.
- Added prohibited file scanner.
- Added dangerous pattern scanner.
- Documented CI validation policy.
- Updated README with CI scope and non-goals.

## CI Gates

- Secret scan.
- Prohibited file scan.
- Dangerous pattern scan.
- Full pytest suite from `src/Dialer`.
- Focused hardening/API pytest subset.

## Safety Boundaries

- No VM access.
- No SSH.
- No deploy.
- No Docker services.
- No database service.
- No GitHub secrets.
- No live API keys.
- No provider egress.
- No ElevenLabs calls.
- No calls to demo or campaign-start endpoints against a live service.

## Local Baseline Before CI

- `python scripts/secret-scan.py`: `SECRET_SCAN_PASSED`.
- Raw `python -m pytest` from repo root failed because the global Python
  interpreter did not have declared test dependencies installed.
- Re-running pytest with the isolated dependency target used in H1.1 passed:
  `223 passed, 3 skipped`.

## Local Validation After CI Changes

- `python scripts/secret-scan.py`: `SECRET_SCAN_PASSED`.
- `python scripts/prohibited-file-scan.py`: `PROHIBITED_FILE_SCAN_PASSED`.
- `python scripts/dangerous-pattern-scan.py`: `DANGEROUS_PATTERN_SCAN_PASSED`.
- Clean temporary venv using only `src/Dialer/requirements-ci.txt`, running
  `python -m pytest` from `src/Dialer`: `223 passed, 3 skipped`.

## Expected Remote CI State

After this branch is pushed, GitHub should start a workflow run for
`hardening/p0-dialer-safety-baseline`. PR #1 stays draft until remote CI is
green and manual review is complete.
