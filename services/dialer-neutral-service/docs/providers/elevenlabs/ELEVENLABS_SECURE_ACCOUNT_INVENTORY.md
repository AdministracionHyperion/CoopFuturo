# ElevenLabs Secure Account Inventory

This inventory lists data names only. It must never contain real values,
provider IDs, phone numbers, webhook secrets, SIP credentials, account IDs, or
live URLs.

## Required Data Names

- `ELEVENLABS_API_KEY_REF`
- `ELEVENLABS_AGENT_REF`
- `ELEVENLABS_PHONE_NUMBER_REF`
- `ELEVENLABS_WEBHOOK_SECRET_REF`
- `ELEVENLABS_WORKSPACE_REF`
- `ELEVENLABS_PROVIDER_MODE`
- `ELEVENLABS_PROVIDER_EGRESS_ENABLED=false`
- `ELEVENLABS_LIVE_CALLS_ENABLED=false`
- `SIP_TRUNK_REF`
- `SIP_PROVIDER_CONFIG_REF`

## No-Secret Policy

- no pegar valores en Git.
- no pegar valores en ChatGPT/Codex.
- Store future values only in an approved Secret Manager workflow.
- Provider mode is disabled by default.
- Provider egress is false by default.
- Live calls are false by default.
- Having an ElevenLabs account does not authorize egress.
- Do not collect or commit a real `agent_id`.
- Do not collect or commit a real `phone_number_id`.
- Do not collect or commit real phone numbers.
- Do not create or commit a real `.env` file.

## Inventory Ownership

| Data name | Purpose | Current state | Future owner |
| --- | --- | --- | --- |
| `ELEVENLABS_API_KEY_REF` | Ref to provider API key secret | Placeholder only | Security and Operations |
| `ELEVENLABS_AGENT_REF` | Ref to configured voice agent identifier | Placeholder only | Voice integration lead |
| `ELEVENLABS_PHONE_NUMBER_REF` | Ref to provider phone resource identifier | Placeholder only | Voice integration lead |
| `ELEVENLABS_WEBHOOK_SECRET_REF` | Ref to webhook signature secret | Placeholder only | Security |
| `ELEVENLABS_WORKSPACE_REF` | Ref to account workspace metadata | Placeholder only | Operations |
| `ELEVENLABS_PROVIDER_MODE` | Runtime mode switch | `disabled` | Engineering |
| `ELEVENLABS_PROVIDER_EGRESS_ENABLED` | Runtime egress gate | `false` | Security |
| `ELEVENLABS_LIVE_CALLS_ENABLED` | Runtime live-call gate | `false` | Security |
| `SIP_TRUNK_REF` | Ref to approved sandbox trunk metadata | Placeholder only | Operations |
| `SIP_PROVIDER_CONFIG_REF` | Ref to approved sandbox SIP config | Placeholder only | Operations |

## Handling Rules

- Values must be entered only in future approved Secret Manager records.
- Only Secret Manager refs may be committed.
- Real provider identifiers must be treated as sensitive operational data.
- Sandbox candidate mode requires refs but still does not enable provider egress.
- A future reviewer must reject any PR that includes real IDs, phone numbers,
  webhook payloads, transcripts, audio links, or secret values.
