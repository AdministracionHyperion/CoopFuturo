# Project Adapter Contract

This service is neutral at the integration boundary. A project must provide
configuration and refs; the dialer core must not hard-code a customer name.

## Required Project Inputs

- `tenant_ref`: stable tenant alias, for example `coop-futuro`.
- `project_ref`: stable project alias, for example `coop-futuro-contact-center`.
- `source`: caller system alias.
- `safe_contact_ref`: internal redacted contact reference.
- `consent.granted=true`.
- `consent_ref`: auditable consent reference.
- `idempotency_key` or `Idempotency-Key` header.
- `agent_ref`: logical alias only, never a provider agent ID.
- `dynamic_variables`: safe string values only.

## Forbidden Inputs

- Real phone numbers.
- Provider phone IDs.
- Provider agent IDs.
- API keys, tokens, passwords or secrets.
- Raw provider payloads.
- Audio URLs.
- Transcript text.

## Endpoint Contract

### Dry Run

`POST /internal/dialer/calls/dry-run`

Expected safe response:

- `status=dry_run_accepted`
- `would_call_provider=false`
- `provider_egress=false`

### Dispatch

`POST /internal/dialer/calls/dispatch`

Expected default response:

- HTTP 403
- `status=blocked`
- `reason=live_dispatch_disabled`
- `would_call_provider=false`
- `provider_egress=false`

Live dispatch requires a separate approval loop, durable idempotency store,
provider readiness, rollback plan and explicit operational gate.

## CoopFuturo Recommended Use

Use this service as the call boundary behind a CoopFuturo application. The app
should call dry-run first, store the audit result, and only request live
dispatch after a future approval gate enables it.
