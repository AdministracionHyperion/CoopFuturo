# ElevenLabs Config Policy

H10 validates conceptual ElevenLabs config without reading `.env`, loading
secrets, calling Secret Manager, importing a provider SDK, or contacting
ElevenLabs.

## Allowed Fields

- `ELEVENLABS_API_KEY_REF`
- `ELEVENLABS_AGENT_REF`
- `ELEVENLABS_PHONE_NUMBER_REF`
- `ELEVENLABS_WEBHOOK_SECRET_REF`
- `ELEVENLABS_WORKSPACE_REF`
- `SIP_TRUNK_REF`
- `SIP_PROVIDER_CONFIG_REF`
- `ELEVENLABS_PROVIDER_MODE`
- `ELEVENLABS_PROVIDER_EGRESS_ENABLED`
- `ELEVENLABS_LIVE_CALLS_ENABLED`

## Required Rules

- Ref fields must contain reference names only.
- Real values are not allowed.
- Real-looking API keys are rejected.
- Real-looking provider agent identifiers are rejected.
- Real-looking provider phone resource identifiers are rejected.
- Phone numbers are rejected.
- Webhook secret values are rejected.
- Provider egress defaults to false.
- Live calls default to false.
- Provider mode defaults to disabled.
- `future_live` is blocked in this sanitized repo.
- `sandbox_candidate` requires refs to be present but does not enable egress.

## H11 SecretRef Validation

Provider refs are parsed through `SecretRef` / `ProviderSecretRefs`. The parser
accepts ref names and placeholders, but rejects real-looking provider values,
API key material, DB URLs, private key material, phone numbers, provider agent
identifiers, and provider number identifiers.

The config policy still does not resolve values. Secret resolution remains
behind `SecretRefResolverPort`, with `DisabledSecretRefResolver` as the default.

## Storage Rule

Future operational values belong only in a separately approved Secret Manager
workflow. Do not paste values into Git, ChatGPT/Codex, tickets, PR bodies,
screenshots, logs, templates, local shell history, or test fixtures.

## Current Decision

The policy is a readiness guard only. It does not approve provider egress,
sandbox dialing, live dialing, production, deploy, VM access, SIP real traffic,
Twilio real traffic, or real customer data.
