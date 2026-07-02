# Provider Config Resolution Rehearsal

H12 adds a synthetic rehearsal for provider config resolution. It validates the
SecretRef boundary with test-only in-memory material and does not connect to a
real Secret Manager.

## Allowed Scope

- Use declared ElevenLabs and SIP refs only.
- Use `InMemoryTestSecretRefResolver` only with `TEST_ONLY` material.
- H13 may also validate the `InMemoryTestSecretManagerResolver` boundary in
  tests, still with `TEST_ONLY` material only.
- Report resolver mode, declared refs, resolved count, blockers and redacted
  fingerprints only.
- Keep provider egress disabled.
- Keep live calls disabled.

## Forbidden Scope

- No real Secret Manager call.
- No real provider value.
- No `.env` read or creation.
- No provider egress.
- No live calls.
- No ElevenLabs call.
- No SIP or Twilio real traffic.
- No values in output, readiness, logs or docs.

## Command

```powershell
python scripts/provider-config-resolution-rehearsal.py
```

Expected safe marker:

```text
PROVIDER_CONFIG_RESOLUTION_REHEARSAL_PASSED
```

H13 defines the Secret Manager adapter contract, H14 adds a GCP skeleton, and
H15 rehearses fake-client resolution. H16+ is required before any specific
backend can be reviewed for real resolution.
