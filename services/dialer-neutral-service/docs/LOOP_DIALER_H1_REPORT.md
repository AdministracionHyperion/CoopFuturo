# Loop Dialer H1 Report

Branch: `hardening/p0-dialer-safety-baseline`

Implemented:

- Idempotency primitives and Postgres store contract.
- Design-only SQL migration for `dialer_idempotency_keys`.
- Hyperion dry-run endpoint.
- Hyperion dispatch endpoint blocked with `live_dispatch_disabled`.
- Production auth and webhook secret guards.
- Post-call outcome sanitizer.
- PII-safe logging helper and targeted call-site updates.
- Contact retry/idempotency design and atomic claim helper.
- Focused tests for hardening controls.

Explicitly not done:

- No VM access.
- No SSH.
- No service restart.
- No deploy.
- No calls to demo or campaign-start endpoints.
- No ElevenLabs or provider egress.
- No real secrets, provider ids or phone numbers.
- No DB migration apply.

Validation commands expected before merge:

- `python scripts/secret-scan.py`
- `python -m pytest src/Dialer/tests`
- `git diff --check`

Local validation result:

- Hardening/API focused suite: `63 passed`.
- Initial full suite after temp dependency target: `192 passed, 31 failed, 3 skipped`.
- H1.1 root cause: pre-existing sanitized placeholder tests used
  `[PHONE_REDACTED]` where the domain expects valid phone numbers; one
  placeholder token was left unquoted and parsed as Python syntax.
- H1.1 fix: added `src/Dialer/tests/fixtures/safe_test_values.py` with
  test-only phone values generated from libphonenumber example metadata at
  import time, then rewired positive phone tests and CSV upload fixtures to use
  those synthetic values. Negative tests still keep invalid placeholders where
  rejection is expected.
- Secret scan allowlist changes: none.
- Phone validation was not relaxed.
- No tests were deleted or converted to skips.
- No calls were made, no ElevenLabs path was invoked, and no provider egress
  occurred during validation.
- H1.1 full suite: `223 passed, 3 skipped`.
- H1.3 review fix: `POST /webhooks/call-status` now enforces the same
  production signature policy as `POST /webhooks/call-completed`; the status
  webhook test coverage was expanded for missing secret, invalid signature,
  test-mode unsigned delivery and valid signed production delivery.
