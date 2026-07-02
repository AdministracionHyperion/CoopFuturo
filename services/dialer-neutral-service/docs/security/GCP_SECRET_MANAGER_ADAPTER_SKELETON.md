# GCP Secret Manager Adapter Skeleton

H14 adds a GCP Secret Manager adapter skeleton to the sanitized dialer. It is a
port-only boundary. It does not import a Google SDK, does not execute a cloud
CLI, does not access GCP, and does not resolve real values.

## Components

- `GcpSecretManagerConfig`: stores refs and disabled switches only.
- `GcpSecretManagerClientPort`: client contract for future implementations.
- `DisabledGcpSecretManagerClient`: runtime default; unavailable by design.
- `FakeGcpSecretManagerClient`: test-only client for synthetic `TEST_ONLY`
  material.
- `GcpSecretManagerResolver`: resolver skeleton mapped to
  `future_gcp_secret_manager`.
- `GcpSecretManagerReadiness`: response-safe GCP status nested under
  Secret Manager readiness.
- `gcp-secret-manager-resolution-rehearsal.py`: H15 offline rehearsal using
  the fake test client only.

## Runtime Posture

- Backend enabled is false.
- Network allowed is false.
- Can resolve is false.
- Implemented is false.
- Stub only is true.
- Secret values exposed is false.
- Provider egress remains false.
- Live calls remain false.

## Forbidden

- No GCP SDK call.
- No cloud CLI execution.
- No service account.
- No credential JSON.
- No secret values.
- No provider egress.
- No live calls.
- No ElevenLabs calls.
- No VM access or deploy.

## Future Work

H15 adds an offline fake-client rehearsal only. Future H16+ or an
INFRA-approved loop is required before a concrete GCP adapter can be
implemented. That future work must add explicit approval, dependency review,
credentials sourcing, audit logging, readiness review, redaction tests, and
rollback guidance.
