# Secret Ref Resolver Boundary

H11 introduces a SecretRef resolver boundary inside the sanitized dialer. It is
a code boundary only. It does not connect to Secret Manager, load cloud
credentials, read `.env`, create secrets, print values, or enable provider
egress.

## Components

- `SecretRef`: validates safe reference names and rejects real-looking provider
  values, API keys, DB URLs, private key material, phone numbers, provider
  agent identifiers, and provider number identifiers.
- `SecretRefResolverPort`: interface for future resolver adapters.
- `DisabledSecretRefResolver`: default runtime resolver. It cannot resolve and
  never returns values.
- `InMemoryTestSecretRefResolver`: test-only resolver for synthetic non-secret
  values.
- `SecretResolutionResult`: safe resolution status with no public value output.
- `ProviderSecretRefs`: grouped provider refs for ElevenLabs and SIP.
- `ProviderConfigResolution`: H12 status-only provider config resolution model.
- `SecretManagerResolverPort`: H13 contract for future Secret Manager adapters.
- `DisabledSecretManagerResolver`: H13 runtime default, unavailable by design.
- `FutureSecretManagerResolver`: H13 no-network stub for future backends.

H12 adds a synthetic rehearsal that uses only `TEST_ONLY` in-memory material. It
validates resolution status without exposing values and without enabling
provider egress.

H13 adds the Secret Manager adapter contract, but keeps all future backends not
implemented and disabled by default.

## Runtime Rule

The default resolver is disabled. Readiness can report that refs are declared,
that the resolver is disabled or unavailable, and that secret values are never
exposed. It must not report actual values.

## Non-Goals

- No Secret Manager call.
- No real provider secret.
- No `.env` read or creation.
- No values in readiness.
- No values in logs.
- No values in tests.
- No provider egress.
- No live calls.
- No VM access.
- No deploy.

## Future Work

A future concrete Secret Manager adapter requires H16+ or an explicitly
approved INFRA change. That future adapter must keep values out of logs,
readiness responses, test fixtures, PR bodies, screenshots, and committed
files, and must remain disabled until approved.
