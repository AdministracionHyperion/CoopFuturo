# API contracts

Canonical TypeScript schemas live in `packages/contracts`.

## ElevenLabs post-call webhook

```json
{
  "lead_id": "lead-123",
  "phone": "+573001112233",
  "first_name": "Valeria",
  "flujo": "A",
  "quiere_continuar": true,
  "conversation_id": "conv-123",
  "ts": "2026-07-02T00:00:00.000Z"
}
```

## WhatsApp handoff

```json
{
  "lead_id": "lead-123",
  "phone": "+573001112233",
  "first_name": "Valeria",
  "flujo": "A",
  "quiere_continuar": true,
  "conversation_id": "conv-123",
  "ts": "2026-07-02T00:00:00.000Z",
  "source": "elevenlabs_post_call",
  "adapter_mode": "webhook"
}
```
