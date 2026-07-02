# GCP Secret Manager Readiness

H14 adds a response-safe GCP section inside Secret Manager readiness.

## Default Shape

```yaml
secret_manager:
  backend: disabled
  gcp:
    backend: future_gcp_secret_manager
    backend_enabled: false
    network_allowed: false
    configured: false
    can_resolve: false
    implemented: false
    stub_only: true
    rehearsal_available: false
    resolver_mode: future_secret_manager
    resolved_refs_count: 0
    secret_values_exposed: false
```

## Safe Signals

- Backend name.
- Whether placeholder refs are declared.
- Whether network is allowed.
- Whether the skeleton can resolve.
- Whether the adapter is implemented.
- Whether offline fake-client rehearsal is available.
- Rehearsal resolver mode and resolved ref count.
- Blockers and warnings.

## Never Exposed

- GCP credentials.
- Service account content.
- API key material.
- Provider IDs.
- Webhook material.
- SIP credentials.
- Synthetic test values.

## Current State

GCP readiness is a planning signal only. The skeleton remains disabled,
network-disabled, not implemented, and unable to resolve outside test-only fake
clients.

H15 may report `rehearsal_available=true` only when the fake test client is
explicitly provided by rehearsal/test code. Runtime readiness remains disabled
by default and never exposes values.
