# GCP Secret Manager Resolution Rehearsal

H15 adds an offline rehearsal for the GCP Secret Manager skeleton. It uses only
placeholder refs and synthetic `TEST_ONLY` material with
`FakeGcpSecretManagerClient`.

## What It Proves

- GCP config accepts safe staging refs.
- The fake client accepts only `TEST_ONLY` material.
- The GCP resolver can resolve synthetic refs in rehearsal mode.
- Provider config resolution can consume the fake GCP resolver.
- GCP readiness can report rehearsal availability without values.
- Provider egress remains false.
- Live calls remain false.

## Command

```powershell
python scripts/gcp-secret-manager-resolution-rehearsal.py
```

Expected safe marker:

```text
GCP_SECRET_MANAGER_RESOLUTION_REHEARSAL_PASSED
```

## Forbidden

- No GCP SDK.
- No gcloud.
- No service account.
- No credential JSON.
- No real Secret Manager call.
- No real GCP Secret Manager call.
- No ElevenLabs call.
- No secret values in output.
- No provider egress.
- No live calls.

## Future Work

Future H16+ is required before any real Secret Manager backend can be
implemented or reviewed. The API key still never enters the repo.
