# ElevenLabs Provider Webhook Capability Matrix

## D02-AUTO-19 Scope

This matrix records the provider webhook capability review for D02 metadata-only staging readiness.
It does not configure ElevenLabs, expose a public webhook, process real provider payloads, access
transcript/audio, enable provider egress, or enable live calls.

## Official Surface Reviewed

Reviewed official ElevenLabs documentation:

- Post-call webhooks workflow: https://elevenlabs.io/docs/eleven-agents/workflows/post-call-webhooks
- Workspace webhooks API list: https://elevenlabs.io/docs/api-reference/webhooks/list
- Workspace webhooks API create: https://elevenlabs.io/docs/api-reference/webhooks/create
- Workspace webhooks API update: https://elevenlabs.io/docs/api-reference/webhooks/update

## Capability Matrix

| Capability | Result | D02 decision |
| --- | --- | --- |
| Provider webhooks supported | Yes | Provider supports callbacks, but this does not authorize staging configuration. |
| Agent-level webhook scope | Unknown / not proven | Do not configure while the scope may affect the workspace. |
| Workspace-level webhook risk | Present | Treat provider webhook configuration as workspace-scope risk until proven otherwise. |
| Private loopback/internal URL support | Not proven | Do not configure a real provider webhook to loopback/internal staging. |
| Public URL requirement | Required for practical provider delivery | Public exposure is out of scope for this loop. |
| Metadata-only event filtering | Not proven | Do not connect a real provider webhook while transcript/audio fields may be delivered. |
| Transcript/audio fields possible | Yes | Keep transcript/audio NO-GO. |
| Signature verification | Supported by provider model | Keep local HMAC verification and replay/idempotency controls. |
| Safe private staging possible | No | Block real provider webhook configuration in D02-AUTO-19. |

## Blocker Classification

Primary blocker: `PUBLIC_WEBHOOK_REQUIRED_BLOCKER`

Additional blockers:

- `WORKSPACE_SCOPE_RISK`
- `CONTENT_FIELD_RISK`
- `METADATA_ONLY_FILTER_UNCONFIRMED`

## Security Decision

D02-AUTO-19 must not request an ElevenLabs API key, must not mutate provider configuration, and must
not connect a real provider webhook. The private staging endpoint remains loopback/internal and is
validated only with synthetic signed payloads.

## Next Gates

Public webhook staging exposure requires a separate loop and this exact phrase:

`APPROVE_PUBLIC_WEBHOOK_STAGING_EXPOSURE`

Real provider metadata-only processing requires a separate loop after public exposure and
metadata-only controls are approved:

`APPROVE_REAL_PROVIDER_WEBHOOK_METADATA_ONLY`

