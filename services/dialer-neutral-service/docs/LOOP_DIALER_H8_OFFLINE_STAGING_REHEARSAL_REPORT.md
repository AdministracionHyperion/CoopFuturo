# Dialer H8 Offline Staging Rehearsal Report

## Scope

H8 adds an offline staging dry-run rehearsal for internal Hyperion endpoints.
It runs entirely in process with a FastAPI test client and is wired into CI.

## Files

- `.github/workflows/ci.yml`
- `scripts/offline-staging-dry-run-rehearsal.py`
- `src/Dialer/tools/offline_staging_dry_run_rehearsal.py`
- `src/Dialer/tests/unit/test_offline_staging_rehearsal.py`
- `docs/staging/OFFLINE_STAGING_DRY_RUN_REHEARSAL.md`
- `docs/staging/STAGING_DRY_RUN_VALIDATION.md`
- `docs/staging/STAGING_GO_NO_GO_DECISION.md`
- `docs/RUNBOOK_INTERNAL_DRY_RUN_STAGING.md`
- `README.md`

## Rehearsal Coverage

- readiness response remains safe.
- dry-run accepts the synthetic staging request.
- same key plus same request replays the same response.
- same key plus changed request returns conflict.
- dispatch remains blocked with `live_dispatch_disabled`.
- `provider_egress=false`.
- `would_call_provider=false`.
- no network, DB, provider, VM, deploy, or live endpoint is used.

## Tests

- `src/Dialer/tests/unit/test_offline_staging_rehearsal.py`
- existing internal Hyperion tests remain the route-level regression suite.
- CI runs `python scripts/offline-staging-dry-run-rehearsal.py` after full
  pytest.

## Safety Confirmations

- No VM access.
- No SSH.
- No deploy.
- No live endpoint.
- No external URL.
- No provider egress.
- No ElevenLabs, SIP, or Twilio call.
- No secrets or `.env`.
- No real phone numbers or provider identifiers.
- No real database or migration apply.
- No audio, transcript, certificate, or private key.

## Next Step

Recommended H9 or INFRA-3 should prepare an approved staging infrastructure
validation path. That future work must still keep live calls and provider
egress disabled until explicit go/no-go approval exists.
