# ElevenLabs Webhook Next Go/No-Go

## Current D02 State

| Gate | State |
| --- | --- |
| Synthetic webhook rehearsal | GO, passed |
| Private staging endpoint | GO, implemented |
| VM loopback/internal validation | GO, passed |
| Public webhook blueprint | GO, non-applied |
| Traefik public staging exposure | GO, synthetic-only |
| Real provider webhook staging | GO, agent override with failure-event metadata only |
| Real provider webhook exposure | GO, connected for `call_initiation_failure` only |
| Durable failure-event handling | GO, metadata-only persisted |
| Transcript QA | NO-GO |
| Audio access | NO-GO |
| Provider egress for calls | NO-GO |
| Live calls | NO-GO |

## D02-AUTO-19 Decision

Real provider metadata-only webhook configuration remains blocked. Official provider documentation
does not prove that ElevenLabs can deliver callbacks to private loopback/internal staging, does not
prove agent-only scope, and does not prove metadata-only delivery without transcript/audio risk.

The private endpoint remains synthetic-only. It must not be registered as a real provider webhook
until a separate public exposure and metadata-only processing design is approved.

## D02-AUTO-20 Public Blueprint

D02-AUTO-20 defines the future public staging route, Nginx template requirements, rollback, kill
switch, metadata-only policy, rate limit, body size limit, and redacted logging requirements. It does
not activate public exposure and does not connect ElevenLabs.

## D02-AUTO-21A Public Synthetic Exposure

D02-AUTO-21A enabled a Traefik public staging route for synthetic signed payloads only. The route
validated HMAC, timestamp freshness, replay protection, idempotency, metadata-only sanitizer output,
wrong-path rejection, body size control, and rollback.

No real provider webhook was connected and no provider payload was processed.

## D02-AUTO-22 Real Provider Gate

The operator approved `APPROVE_REAL_PROVIDER_WEBHOOK_METADATA_ONLY`. The loop used the ElevenLabs
API key only in memory, created one HMAC webhook, installed the webhook secret only on the VM, and
attached the webhook through the staging agent override with only `call_initiation_failure` enabled.

Read-only verification found the staging agent override references the created webhook, transcript
and audio events are disabled, and `send_audio` is disabled. The public route accepted a signed
real-provider-mode synthetic payload and stripped transcript, audio, PII, provider IDs, API-key-like
content, and SIP-password-like content. No real provider payload was received and no calls were
made.

## Required Future Gates

The current provider webhook state is enough to receive metadata-only failure callbacks for the
staging agent, but it is not a pilot approval and it does not validate successful post-call
transcript delivery.

Transcript QA and audio access remain blocked by their own D02-AUTO-15 gates.

Additional controlled calls require a separate pilot loop gate:

`APPROVE_SINGLE_CONTROLLED_PILOT_CALL`

## D02-AUTO-23 Durable Event Gate

D02-AUTO-23 added durable metadata-only handling for `call_initiation_failure`.
Synthetic real-provider-mode payloads validated signed delivery, replay handling, idempotency
conflict handling, sanitizer stripping, audit record creation, and staging persistence.

The durable store keeps hashes and allowlisted metadata only. It does not persist raw provider
payloads, transcript, audio, phone numbers, DDI values, raw provider IDs, API keys, webhook secrets,
or SIP credentials.

The next controlled metadata call gate is:

`APPROVE_SINGLE_CONTROLLED_WEBHOOK_METADATA_CALL`

