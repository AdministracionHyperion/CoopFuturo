# Secret Manager Adapter Contract

H13 defines the Secret Manager adapter contract for the sanitized dialer. It is
a boundary and readiness model only. It does not connect to any real backend,
does not resolve runtime values, and does not enable provider egress.

## Components

- `SecretManagerBackend`: supported backend names, including disabled, future
  managed backends, and the test-only in-memory backend.
- `SecretManagerResolverPort`: contract for `can_resolve`, `resolve`,
  `describe`, and `health`.
- `DisabledSecretManagerResolver`: default runtime resolver. It cannot resolve
  and returns only unavailable status.
- `FutureSecretManagerResolver`: contract stub for future backends. It always
  returns not implemented and never calls a cloud API.
- `InMemoryTestSecretManagerResolver`: test and rehearsal resolver only. It
  accepts synthetic `TEST_ONLY` material and redacts all output.
- `SecretManagerHealth`: response-safe health status with no values.
- `SecretManagerReadiness`: readiness section for backend, availability,
  blockers, warnings, and `secret_values_exposed=false`.
- `GcpSecretManagerResolver`: H14 skeleton for the future GCP backend. It is
  disabled by default and does not call GCP.
- GCP resolution rehearsal: H15 offline validation with fake test client only.

## Default Runtime

- Backend is disabled.
- Configured is false.
- Available is false.
- Can resolve is false.
- Secret values exposed is false.
- Provider egress remains false.
- Live calls remain false.

## Future Backends

The future AWS, Azure, GitHub environment, Doppler, 1Password, and Vault
backends are declared as names only. The future GCP backend has an H14 skeleton
only and is still not implemented for real resolution.

Any H16+ implementation must add a specific backend adapter, approval record,
tests, redaction review, operational runbook, and CI validation before use.

## Prohibited

- No cloud secret calls.
- No GCP SDK calls.
- No cloud CLI execution.
- No gcloud.
- No API key material in the repo.
- No values in readiness or logs.
- No `.env` read or creation.
- No GitHub secret creation.
- No provider egress.
- No live calls.
- No ElevenLabs calls.
- No VM access or deploy.

H15 does not change the runtime contract. It proves only offline fake-client
resolution and still requires H16+ before real backend work.
