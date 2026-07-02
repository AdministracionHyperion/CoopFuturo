# Secret Manager Readiness

H13 adds a safe `secret_manager` readiness section to internal readiness
output. The section reports status only and never returns values.

## Default Shape

```yaml
secret_manager:
  backend: disabled
  gcp:
    backend: future_gcp_secret_manager
    network_allowed: false
    can_resolve: false
    implemented: false
    stub_only: true
  configured: false
  available: false
  can_resolve: false
  secret_values_exposed: false
  blockers:
    - secret_manager_disabled
```

## Safe Signals

- Backend name.
- Whether config refs are declared.
- Whether a resolver is available.
- Whether the resolver can resolve.
- Blockers and warnings.
- `secret_values_exposed=false`.

## Never Exposed

- API key material.
- Provider IDs.
- Webhook material.
- SIP credentials.
- Database URLs.
- Synthetic test values.
- Cloud credentials.

## Current State

Runtime remains disabled. Future backends remain not implemented. Provider
egress remains false. Live calls remain false. H16+ is required before a
specific backend implementation can be reviewed.

H14 adds a nested GCP skeleton readiness section. It is a planning signal only:
network remains false, implementation remains false, and real GCP access is
still no-go.
