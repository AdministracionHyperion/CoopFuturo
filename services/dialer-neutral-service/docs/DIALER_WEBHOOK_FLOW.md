# Dialer Webhook Flow

Endpoints:

- `POST /webhooks/call-completed`
- `POST /webhooks/call-status`

`/webhooks/call-completed`:

1. Lee raw body para verificar firma.
2. Si `ELEVENLABS_WEBHOOK_SECRET` existe, valida `ElevenLabs-Signature` con HMAC SHA-256.
3. Si el secreto falta, acepta sin firma y registra warning. Esto no debe permitirse en produccion.
4. Normaliza envelope ElevenLabs o payload legacy plano.
5. Requiere `conversation_id`.
6. Retorna `202 Accepted`.
7. Procesa en background: GCS conceptual, AMD, update DB y feedback ASR.

Riesgo principal:

- `RecordCallOutcomeUseCase` mezcla `webhook_payload` en `outcome_data`; si el payload trae `transcript`, `audio_url`, `audio_b64` o metadata sensible, puede persistirse en Postgres.

`/webhooks/call-status`:

- Best-effort.
- Responde `ok`.
- No persiste estado segun codigo observado.

Hardening requerido:

- Firma obligatoria en prod.
- Rechazo de payloads sin HMAC.
- No persistir payload crudo.
- Separar referencias seguras a GCS de datos raw.
