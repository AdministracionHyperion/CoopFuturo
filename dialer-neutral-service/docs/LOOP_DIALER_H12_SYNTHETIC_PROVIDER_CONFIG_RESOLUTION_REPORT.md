# Dialer H12 Synthetic Provider Config Resolution Report

## Scope

H12 adds a safe rehearsal for provider config resolution using declared refs and
test-only synthetic material. It does not connect to Secret Manager, call
ElevenLabs, enable provider egress, touch a VM, deploy, read `.env`, or place
calls.

## Code

- `src/Dialer/core/domain/providers/provider_config_resolution.py`
- `src/Dialer/core/domain/secrets/secret_ref_resolver.py`
- `src/Dialer/core/domain/secrets/secret_ref_policy.py`
- `src/Dialer/tests/fixtures/synthetic_provider_refs.py`
- `src/Dialer/tools/provider_config_resolution_rehearsal.py`
- `scripts/provider-config-resolution-rehearsal.py`

## Tests

- `src/Dialer/tests/unit/test_provider_config_resolution.py`
- `src/Dialer/tests/unit/test_provider_config_resolution_rehearsal.py`
- `src/Dialer/tests/unit/test_synthetic_provider_refs.py`
- `src/Dialer/tests/unit/test_elevenlabs_readiness_secret_resolution.py`
- `src/Dialer/tests/unit/test_secret_ref_resolver.py`

## Safety Confirmations

- No VM access.
- No SSH.
- No deploy.
- No live calls.
- No provider egress.
- No ElevenLabs call.
- No Secret Manager call.
- No Twilio or SIP real call.
- No secrets or real `.env` file.
- No real provider IDs.
- No real phone numbers.
- No real customer data.
- No DB access or migration apply.

## Validation

Latest local validation:

- `python scripts/secret-scan.py`: pass.
- `python scripts/prohibited-file-scan.py`: pass.
- `python scripts/dangerous-pattern-scan.py`: pass.
- Full `python -m pytest` from `src/Dialer`: pass.
- `python scripts/offline-staging-dry-run-rehearsal.py`: pass.
- `python scripts/provider-config-resolution-rehearsal.py`: pass.
- Focused provider config, SecretRef, ElevenLabs readiness and gate tests:
  pass.
- `git diff --check`: pass.
- Dangerous grep review for provider IDs, secrets, numbers, DB URLs and private
  keys: pass for H12 files; global matches are historical placeholders/tests.

## H12 Decision

H12 is no-go for real Secret Manager integration, sandbox provider egress, live
calls, production, VM changes, deploys, real SIP, real Twilio, real ElevenLabs
calls and real customer data. H13 can define a future Secret Manager adapter
contract, still disabled by default.
