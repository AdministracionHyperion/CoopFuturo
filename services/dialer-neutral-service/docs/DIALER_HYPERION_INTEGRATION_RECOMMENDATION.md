# Hyperion Integration Recommendation

Recomendacion: C) Hibrido con `InternalDialerAdapter` como frontera.

No usar todavia:

- `POST /api/demo/call` como contrato de Hyperion.
- `POST /api/campaigns/{campaign_id}/start` como contrato directo de Hyperion.

Motivo:

- Ambos caminos pueden disparar llamadas reales.
- Falta idempotencia persistida en llamada unitaria.
- Falta dry-run real.
- Hay riesgos de persistencia de payload raw post-call.
- El dispatcher actual no parece durable.

Contrato futuro recomendado:

- Endpoint interno separado de demo/UI.
- Policy gates obligatorios antes de dial-out.
- `external_request_id` como idempotency key.
- Consentimiento explicito y auditable.
- Referencias a secretos, no valores.
- Provider config validada por alias/logical name.
- Runbook y approval path para activar llamadas reales.
- Auditoria por tenant/caso de uso.

El adapter debe poder elegir:

- Driver directo a ElevenLabs para casos controlados.
- Driver al Dialer actual para campanas/rotacion DDI cuando este hardened.

Estado H1 baseline:

- Dry-run interno disponible en `POST /internal/hyperion/calls/dry-run`.
- Dispatch interno existe solo como contrato bloqueado en `POST /internal/hyperion/calls/dispatch`.
- El contrato sigue sin habilitar llamadas reales.
- La integracion live queda bloqueada hasta integrar claim atomico del dispatcher,
  store persistente real de idempotencia, CI verde y aprobacion operacional.
