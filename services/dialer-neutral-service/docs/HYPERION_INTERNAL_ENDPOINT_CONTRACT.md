# Hyperion Internal Endpoint Contract

## Dry-run

`POST /internal/hyperion/calls/dry-run`

Required:

- `Idempotency-Key` header, or body `idempotency_key`.
- `safe_contact_ref`.
- `consent.granted=true`.
- `consent_ref`.

Idempotency:

- First request for a scope/key claims the key and stores the safe response.
- Same key and same logical request replays the stored response.
- Same key with a different logical request returns `409`.
- Header and body idempotency key values must match when both are present.
- Stable hashing excludes the idempotency key, request timestamps and
  correlation/request IDs.

Forbidden anywhere in the payload:

- `phone`, `phoneNumber`, `to_number`, `from_number`.
- `agent_id`, `phone_number_id`.
- Real-looking provider ids.
- Raw transcript, raw payload, audio URL, recording URL, audio base64.
- Token, secret, API key or password material.

Response:

```json
{
  "status": "dry_run_accepted",
  "idempotency_key": "hyperion-key-001",
  "internal_call_id": "dryrun_synthetic",
  "blocked_reasons": [],
  "would_call_provider": false,
  "provider_egress": false
}
```

## Dispatch

`POST /internal/hyperion/calls/dispatch`

Required:

- Same safe payload contract as dry-run.
- `Idempotency-Key` header, or body `idempotency_key`.

The sanitized repo keeps live dispatch explicitly blocked and idempotent:

```json
{
  "status": "blocked",
  "reason": "live_dispatch_disabled",
  "provider_egress": false,
  "would_call_provider": false
}
```

Same key and same request replays the blocked response. Same key with a
different request returns `409`. Dispatch never calls a provider.

## Runtime Readiness

`GET /internal/hyperion/readiness`

This read-only internal endpoint reports static readiness gates. It does not
connect to Postgres, does not call ElevenLabs, does not dial numbers and does
not perform provider egress.

The response includes:

- runtime environment classification;
- idempotency store mode;
- idempotency readiness;
- migration readiness;
- dry-run readiness;
- dispatch readiness;
- dispatch blocked reason;
- effective provider egress flag;
- effective live dispatch flag;
- warnings;
- blockers.

In this sanitized repo:

- `dispatch_ready` is always false;
- `dispatch_blocked_reason` includes `live_dispatch_disabled`;
- `provider_egress_enabled` is always false;
- `live_dispatch_enabled` is always false.
