# LOOP Dialer H5 Idempotency Integration Report

## Summary

H5 integrates idempotency behavior into the sanitized internal Hyperion
endpoints:

- `POST /internal/hyperion/calls/dry-run`
- `POST /internal/hyperion/calls/dispatch`

Both endpoints now require `Idempotency-Key` or body `idempotency_key`, compute
a stable request hash, claim an idempotency record, persist the safe response,
replay same-key/same-request responses, and reject same-key/different-request
conflicts.

## Stable Request Hash

Implemented in `core.domain.idempotency.request_hash`:

- Sorts object keys deterministically.
- Excludes `idempotency_key`.
- Excludes transport metadata such as request timestamps and
  correlation/request IDs.
- Produces a SHA-256 digest only; raw payload values are not logged.

Forbidden internal payload fields are still rejected before endpoint processing,
including phone/provider IDs, raw transcript/payload fields, audio fields, and
token/secret/password/API-key material.

## Store

Implemented `InMemoryIdempotencyStore` for sanitized tests and local runtime.
It implements the existing `IIdempotencyStore` port:

- `claim_key`
- `find_existing`
- `mark_completed`
- `mark_failed`

The future `PostgresIdempotencyStore` remains design/runtime code only. Its
claim flow was aligned with the documented expiration behavior, but no
production migration was applied.

## Dry-Run Behavior

- First key/request: returns `202 dry_run_accepted`.
- Same key/same request: returns the stored safe response with the same
  `internal_call_id`.
- Same key/different request: returns `409`.
- Missing or unsafe idempotency key: rejected.
- `provider_egress=false` and `would_call_provider=false` always.
- No provider object is invoked.

## Dispatch Behavior

- First key/request: returns `403 blocked` with `live_dispatch_disabled`.
- Same key/same request: returns the stored blocked response.
- Same key/different request: returns `409`.
- Missing or unsafe idempotency key: rejected.
- `provider_egress=false` and `would_call_provider=false` always.
- No provider object is invoked.

## Not Done

- No VM access.
- No SSH.
- No deploy.
- No live calls.
- No `/api/demo/call` invocation.
- No `/api/campaigns/{campaign_id}/start` invocation against a live server.
- No ElevenLabs call.
- No provider egress.
- No real external DB.
- No production DB migration applied.
- No `.env`, secrets, real provider IDs, real phone IDs, audio, transcripts,
  certificates or private keys added.

## Production Follow-Up

- Apply `docs/migrations/001_idempotency_keys.sql` through an approved
  migration process.
- Wire `PostgresIdempotencyStore` through runtime configuration.
- Validate in staging without live provider egress.
- Obtain operational approval before any live dispatch enablement.
