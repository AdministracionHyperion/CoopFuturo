# Security baseline

## Public repository rules

- No `.env`, `.local`, provider credentials, SIP credentials, raw DDI inventory, customer data, browser sessions, transcripts, audio, or private provider IDs.
- Secret scanning runs in CI and locally with `npm run secret:scan`.
- Provider mutation scripts must be safe-by-default and require explicit runtime flags.

## Webhooks

- ElevenLabs post-call webhooks require HMAC validation.
- Payloads must be idempotent by `conversation_id`.
- `quiere_continuar=false` must never create WhatsApp handoff.
- WhatsApp handoffs to external systems are signed when `WHATSAPP_HANDOFF_WEBHOOK_SECRET` is configured.

## Live action gates

Real calls require:

- `PROVIDER_EGRESS_ENABLED=true`
- `LIVE_CALLS_ENABLED=true`
- `approval_phrase=APPROVE_COOPFUTURO_LIVE_CALL`
- valid provider credentials outside git

WhatsApp RPA requires:

- `ENABLE_WHATSAPP_RPA=true`
- `WHATSAPP_RPA_CONFIRM_SEND=true`
