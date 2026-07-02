# ElevenLabs Secret Ref Resolution

H11 adds a resolver boundary for ElevenLabs and SIP refs. The boundary is
disabled by default and does not resolve real secrets.

## Ref Groups

- `ELEVENLABS_API_KEY_REF`
- `ELEVENLABS_AGENT_REF`
- `ELEVENLABS_PHONE_NUMBER_REF`
- `ELEVENLABS_WEBHOOK_SECRET_REF`
- `SIP_TRUNK_REF`
- `SIP_PROVIDER_CONFIG_REF`

Refs are names only. They are not provider values.

## Readiness Output

Readiness may report:

- whether required refs are declared;
- whether the resolver is available;
- resolver mode: `disabled`, `in_memory_test`, or `future_secret_manager`;
- whether required refs are resolvable;
- `secret_values_exposed=false`.

Readiness must not report API key material, provider identifiers, phone
resource identifiers, webhook material, SIP credentials, or resolved values.

## Current State

- Default resolver: `disabled`.
- Secret Manager contract: defined in H13 and disabled by default.
- Future GCP backend: H14 skeleton only, no real GCP access.
- Other future Secret Manager backends: not implemented.
- Provider egress: false.
- Live calls: false.
- Production: no-go.

## Test Boundary

`InMemoryTestSecretRefResolver` is allowed only in tests and only with
synthetic non-secret values. It must never be wired as the default runtime
resolver.

H12 reinforces this rule: in-memory values must be explicitly marked
`TEST_ONLY`, must not look like provider IDs, phone resources, API keys,
webhook material or E.164 numbers, and must never appear in readiness or script
output.

H13 adds a Secret Manager resolver contract and readiness section. The default
backend remains disabled, future backends return not implemented, and the API
key still never enters the repo.

H14 adds a GCP skeleton only. It does not use a GCP SDK, does not execute a
cloud CLI, does not use a service account, and does not authorize ElevenLabs
egress.
