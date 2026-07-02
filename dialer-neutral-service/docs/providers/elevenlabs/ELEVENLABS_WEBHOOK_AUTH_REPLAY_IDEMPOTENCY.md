# ElevenLabs Webhook Auth Replay Idempotency

## Current State

D02-AUTO-16 added a synthetic webhook rehearsal. D02-AUTO-17 adds a private staging-only endpoint
for the same synthetic contract. It does not expose a public webhook, does not open firewall or
proxy paths, does not call ElevenLabs, and does not process real webhook payloads.

## Signature Model

The synthetic rehearsal signs the canonical JSON body with HMAC-SHA256 and a TEST_ONLY signing
material. The header format mirrors the expected provider style:

`t=<unix_timestamp>,v0=<hex_digest>`

The rehearsal verifies:

- missing signature is rejected;
- invalid signature is rejected;
- stale timestamp is rejected;
- valid signature is accepted.

Real webhook signing material must remain in a future secret backend. No real signing material is
stored in this repo.

The private endpoint accepts the signature through `X-Hyperion-Webhook-Signature` and the timestamp
through `X-Hyperion-Webhook-Timestamp`. The signing material must be TEST_ONLY and must be supplied
by staging/test config, not committed files.

## Replay Model

The rehearsal uses an in-memory event replay guard. Each synthetic event id can be claimed once.
Reusing the same event id with a new idempotency key is rejected as `replayed_event_id`.

This is not a durable production replay store. Public webhook staging requires a separate approval
loop and a persistent replay/idempotency backend decision.

## Idempotency Model

The rehearsal requires an idempotency key for every synthetic event.

- Same key and same canonical payload returns a replayed response.
- Same key and different canonical payload returns `idempotency_conflict`.
- Missing or unsafe idempotency key is rejected.

The rehearsal stores no provider values and persists no raw payloads.

The private endpoint applies the same policy at request time:

- `Idempotency-Key` is required;
- `X-Hyperion-Webhook-Event-Id` is required;
- same key and same payload returns an idempotent replay response;
- same key and different payload returns a conflict;
- replayed event IDs with a new idempotency key are rejected.

## Next Gate

Loopback/internal VM validation passed in D02-AUTO-18B with TEST_ONLY payloads only. The next safe
step is private metadata-only provider webhook staging behind explicit approval. Public webhook
exposure, real payload processing, transcript QA, audio access, or any new provider call requires a
separate future approval loop.
