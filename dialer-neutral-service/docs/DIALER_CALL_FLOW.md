# Dialer Call Flow

## Demo call

1. Cliente llama `POST /api/demo/call` con `phone`, `consent=true` y `dynamic_vars` opcional.
2. El endpoint exige `X-Demo-Api-Key`.
3. Valida rate limit in-memory por IP/key.
4. Valida consentimiento.
5. Valida ventana legal Colombia salvo override especifico de demo.
6. Usa `DEMO_AGENT_ID` y `DEMO_DDI_PHONE_NUMBER_ID`.
7. Llama `ElevenLabsCallProvider.initiate_call(...)`.
8. Inserta auditoria en `demo_calls_audit` con telefono hasheado.

Riesgos:

- No hay idempotency key persistida.
- El rate limit es in-memory.
- Es un endpoint real de llamada, no sandbox.

## Campaign

1. `POST /api/campaigns/` crea campana en draft.
2. `POST /api/campaigns/{campaign_id}/contacts` carga CSV/XLSX.
3. `POST /api/campaigns/{campaign_id}/start` crea dispatcher in-memory.
4. El dispatcher consume contactos pending.
5. Aplica compliance Colombia y DNC si esta disponible.
6. Reclama atomicamente el contacto: `pending` -> `dispatching`, con
   incremento de `attempts`.
7. Si el claim falla, el contacto se omite y no hay provider egress.
8. Si el claim pasa, selecciona DDI por ASR o fallback estatico.
9. Llama ElevenLabs con `agent_id`, `phone_number_id`, destino y variables dinamicas.
10. Persiste `conversation_id`, DDI y estado en Postgres.
11. El webhook post-call actualiza outcome y feedback.

Riesgos:

- Dispatcher y cola son in-memory.
- Retry/DLQ existen pero no parecen inyectados en el dispatcher actual.
- Stale `dispatching` recovery sigue pendiente; un crash despues del claim y
  antes de outcome requiere reconciliacion por timeout.
