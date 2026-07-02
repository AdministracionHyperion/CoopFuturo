# ElevenLabs Webhook Sanitizer Rehearsal

## Purpose

The D02-AUTO-16 rehearsal proves that synthetic post-call webhook payloads can be authenticated,
deduplicated, made idempotent, and reduced to metadata-only evidence before any public webhook or
real payload is introduced.

## Synthetic Fixtures

Fixtures live under `src/Dialer/tests/fixtures/webhook/` and are marked TEST_ONLY. They cover:

- valid completed call metadata;
- valid failed call metadata;
- payload containing transcript/audio/raw payload placeholders;
- replayed event id;
- invalid signature;
- missing idempotency key.

Fixtures use placeholders only. They do not contain real phone numbers, DDI values, provider IDs,
API keys, SIP credentials, transcript, audio, or raw provider payload.

## Sanitizer Contract

The webhook sanitizer wraps the metadata-only post-call sanitizer and adds webhook-specific policy
evidence. It keeps only:

- event type;
- event id hash, not raw event id;
- conversation/call status;
- timestamps;
- duration;
- end reason;
- provider status class;
- call completed flag;
- answered flag;
- sanitized error class.

It blocks:

- transcript;
- audio URL or audio bytes;
- summary;
- analysis;
- raw payload;
- phone numbers;
- DDI;
- provider IDs;
- API-key fields;
- SIP-secret fields.

## Rehearsal Commands

```powershell
python scripts/post-call-webhook-rehearsal.py
python scripts/post-call-webhook-private-endpoint-rehearsal.py
```

Expected output:

```text
POST_CALL_WEBHOOK_REHEARSAL_PASSED
POST_CALL_WEBHOOK_PRIVATE_ENDPOINT_REHEARSAL_PASSED
```

These commands use no network, no provider account, no public webhook, no transcript/audio access,
and no live call path. The private endpoint rehearsal exercises the FastAPI route with TestClient,
so it validates request handling without opening any port.
