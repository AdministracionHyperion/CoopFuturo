# DIALER READONLY AUDIT REPORT

Fecha: 2026-06-27  
Modo: auditoria read-only sanitizada  
VM: Contabo, host `vmi3240024`  

## 0. Alcance y restricciones aplicadas

Se audito el servicio Dialer sin modificar archivos remotos, sin reiniciar servicios, sin detener contenedores, sin hacer deploy, sin ejecutar llamadas, sin invocar endpoints de dispatch, sin leer `.env`, sin copiar bases de datos y sin copiar logs crudos.

No se imprimen valores de secretos, tokens, API keys, numeros reales, transcripts, audios ni certificados. Donde aparece configuracion sensible, solo se listan nombres de variables.

## 1. Ubicacion del servicio

Raiz operativa del stack:

- `/opt/ia-calls`

Raiz del codigo del Dialer API:

- `/opt/ia-calls/Dialer_Calls_Old_Verified-main/Dialer_Calls_Old_Verified-main/Dialer`

Archivo Compose productivo:

- `/opt/ia-calls/docker-compose.prod.yml`

El stack contiene tambien `WebApp`, `AMD-main`, `Asr-Api`, `postgres`, `redis`, `prometheus` y `grafana`.

## 2. Runtime detectado

- Lenguaje principal: Python.
- Framework API: FastAPI + Uvicorn.
- Entrada runtime: `python -m uvicorn adapters.primary.api.app:app --host 0.0.0.0 --port 8080 --workers 4 ...`
- Dependencias visibles: `aiohttp`, `asyncpg`, `backoff`, `phonenumbers`, `slowapi`, `redis`, Google Cloud Storage SDK, FastAPI.
- Frontend asociado: Next.js en `/opt/ia-calls/WebApp`.

## 3. Proceso / servicio que lo ejecuta

El Dialer corre en Docker Compose, no en PM2 ni como systemd unit propia.

Contenedor activo:

- `ia-dialer-api`
- Imagen: `ia-calls/dialer-api:prod`
- Servicio Compose: `dialer-api`
- Estado observado: `Up ... (healthy)`

Orquestador host:

- `docker.service` activo.
- `containerd.service` activo.

PM2 existe en la VM, pero los procesos PM2 observados pertenecen a otros proyectos, no al Dialer.

## 4. Puertos

Puertos del stack `ia-calls` segun `docker compose -f docker-compose.prod.yml ps`:

- `ia-dialer-api`: `8080/tcp` interno.
- `ia-webapp`: `3000/tcp` interno.
- `ia-amd`: `8000/tcp` interno.
- `ia-asr`: `8001/tcp` interno.
- `ia-postgres`: `5432/tcp` interno.
- `ia-redis`: `6379/tcp` interno.
- `ia-prometheus`: `9090/tcp` interno.
- `ia-grafana`: `3000/tcp` interno.

Exposicion externa esperada:

- Traefik escucha `80` y `443`.
- Label de Traefik para Dialer API: `Host(api.${DOMAIN})` -> servicio interno `dialer-api:8080`.

Nota: la VM tiene otros puertos publicados por otros proyectos. No deben atribuirse al Dialer sin validar el contenedor propietario.

## 5. Endpoints HTTP detectados

Meta:

- `GET /`
- `GET /health`
- `GET /health/ready`

Auth:

- `POST /api/auth/login`
- `POST /api/auth/logout`
- `GET /api/auth/me`
- `POST /api/auth/sso/nextvoice`

Demo / llamada unitaria real:

- `POST /api/demo/call`
- Header: `X-Demo-Api-Key`
- Body: `phone`, `consent`, `dynamic_vars?`
- Respuesta: `call_id`, `conversation_id`, `status`

Campanas:

- `GET /api/campaigns/`
- `POST /api/campaigns/`
- `GET /api/campaigns/stats`
- `GET /api/campaigns/{campaign_id}`
- `POST /api/campaigns/{campaign_id}/contacts`
- `POST /api/campaigns/{campaign_id}/start`
- `POST /api/campaigns/{campaign_id}/pause`
- `POST /api/campaigns/{campaign_id}/stop`
- `POST /api/campaigns/{campaign_id}/cancel`

Catalogos / operacion:

- `GET /api/agents/`
- `GET /api/agents/{agent_id}`
- `GET /api/ddis/`
- `GET /api/ddis/{phone_number_id}`
- `POST /api/ddis/`
- `GET /api/calls/`
- `GET /api/calls/by-conversation/{conversation_id}`
- `GET /api/scheduler/`
- `GET /api/scheduler/schedule`
- `POST /api/scheduler/cps`
- `POST /api/scheduler/retrain`
- `GET /api/analytics/campaigns`
- `GET /api/analytics/amd-breakdown`
- `GET /api/analytics/hourly`

Webhooks:

- `POST /webhooks/call-completed`
- `POST /webhooks/call-status`

## 6. Flujo de lanzamiento de llamada

### Llamada unitaria demo

Endpoint: `POST /api/demo/call`.

Contrato esperado:

```json
{
  "phone": "<E.164 o numero normalizable>",
  "consent": true,
  "dynamic_vars": {
    "key": "value"
  }
}
```

Caracteristicas:

- No usa JWT; usa header `X-Demo-Api-Key`.
- Requiere variables `DEMO_API_KEY`, `DEMO_AGENT_ID`, `DEMO_DDI_PHONE_NUMBER_ID`.
- Exige `consent=true`.
- Aplica validacion horaria Ley 2300 salvo `DEMO_ALLOW_OUT_OF_WINDOW`.
- Inserta auditoria en `demo_calls_audit` con telefono hasheado, no telefono claro.
- Llama directamente a ElevenLabs por `provider.initiate_call(...)`.
- No usa la cola principal ni estadisticas de campana.
- Rate limit implementado actualmente in-memory por proceso, no Redis.

### Campana

Flujo:

1. `POST /api/campaigns/`
   - Body: `name`, `agent_id`, `target_calls?`
2. `POST /api/campaigns/{campaign_id}/contacts`
   - `multipart/form-data`, campo `file`.
   - Soporta `.csv`, `.xlsx`, `.xls`.
   - Columnas aceptadas para telefono: `phone`, `telefono`, `number`.
   - Nombre: `first_name` o `nombre`.
   - Apellido: `last_name` o `apellido`.
   - Otras columnas pasan a `dynamic_vars`.
3. `POST /api/campaigns/{campaign_id}/start`
   - Sin body.
   - Crea un dispatcher in-memory.
   - Stream de contactos `pending`.
   - Valida compliance/DNC.
   - Selecciona DDI por ASR o fallback estatico.
   - Llama a ElevenLabs.
   - Persiste `conversation_id`, DDI, estado y resultado.

No se detecto un endpoint generico seguro tipo `POST /dispatch` con idempotency key.

## 7. Relacion con ElevenLabs

El Dialer usa ElevenLabs directamente.

Adaptador principal:

- `adapters/secondary/elevenlabs/elevenlabs_call_provider.py`

Endpoint ElevenLabs usado para llamadas:

- `POST https://api.elevenlabs.io/v1/convai/sip-trunk/outbound-call`

Payload construido:

```json
{
  "agent_id": "<agent_id>",
  "agent_phone_number_id": "<phone_number_id>",
  "to_number": "<destino>",
  "conversation_initiation_client_data": {
    "dynamic_variables": {}
  }
}
```

Tambien soporta `conversation_config_override.agent.first_message` si se pasa `custom_message`, aunque no se observo expuesto en los endpoints publicos auditados.

Otras integraciones ElevenLabs:

- Listar agentes: `/convai/agents`.
- Listar/consultar phone numbers: `/convai/phone-numbers`.
- Importar numero SIP: `/convai/phone-numbers`.
- Consultar conversacion: `/convai/conversations/{conversation_id}`.
- Webhook post-call recibido en `/webhooks/call-completed`.

Retries del adaptador:

- Reintenta `aiohttp.ClientConnectionError` y `ElevenLabsRateLimitError`.
- No reintenta `asyncio.TimeoutError` porque el POST de outbound call no es idempotente y podria duplicar llamadas.
- Timeout por request: 90 segundos.

## 8. Relacion con SIP / DID provider

Modelo detectado:

- El Dialer usa ElevenLabs Conversational AI sobre SIP trunk.
- Los DDIs se registran como phone numbers de ElevenLabs.
- `phone_number_id` de ElevenLabs se usa como caller ID tecnico para outbound.

Codigo SIP:

- `ElevenLabsPhoneRepo.import_sip_number(...)`.
- `build_voipcentral_trunk_config(...)`.

Variables SIP referenciadas por codigo:

- `SIP_DOMAIN`
- `SIP_USERNAME`
- `SIP_PASSWORD`
- `SIP_TRANSPORT`
- `SIP_PORT`

Observaciones:

- El codigo menciona VoIPCentral como configuracion por defecto.
- El schema `ddis.provider` usa default `telyaco`.
- El adaptador ASR marca DDIs seleccionados con provider `telyaco`.
- La ruta de DDIs tambien reconoce que ElevenLabs puede reportar providers como `sip_trunk` o `twilio`.
- No se encontro adaptador activo de dial-out directo a Twilio/Telnyx/Plivo/Vonage dentro del Dialer API. La llamada sale por ElevenLabs.
- No se confirmaron valores runtime de `SIP_*` porque no se leyo `.env`.

## 9. Webhooks / post-call

Endpoint principal:

- `POST /webhooks/call-completed`

Acepta:

- Envelope ElevenLabs con `type`, `event_timestamp`, `data`.
- Formato legacy plano con `conversation_id`, `audio_url`, etc.

Campos normalizados:

- `conversation_id`
- `agent_id`
- `status`
- `metadata`
- `transcript`
- `summary`
- `event_type`
- `audio_b64` para `post_call_audio`
- `audio_url` para eventos de transcripcion o legacy

Seguridad:

- Verifica header `ElevenLabs-Signature` con HMAC SHA-256 si `ELEVENLABS_WEBHOOK_SECRET` esta configurado.
- Si `ELEVENLABS_WEBHOOK_SECRET` no esta configurado, acepta payloads sin firma y solo loguea warning. No se verifico el valor runtime por restriccion de no leer secretos.

Procesamiento:

- Retorna `202 Accepted` rapido.
- Procesa en background.
- Busca llamada por `conversation_id`.
- Sube audio/transcript a GCS si hay credenciales GCS.
- Ejecuta AMD si hay audio y AMD habilitado.
- Actualiza `calls` con estado final, duracion, URLs GCS, resumen y `outcome_data`.
- Publica feedback a ASR si hay publisher configurado.

Endpoint secundario:

- `POST /webhooks/call-status`
- Best-effort: loguea `conversation_id` y responde `ok`; no persiste estado.

## 10. DB / cola / retries / idempotencia

DB:

- Postgres (`ia-postgres`).
- Tablas detectadas:
  - `campaigns`
  - `contacts`
  - `calls`
  - `ddis`
  - `call_ml_features`
  - `contact_retry_schedule`
  - `dead_letter_queue`
  - `demo_calls_audit`
- Vista materializada: `campaign_stats`.

Cola:

- El dispatcher actual usa `asyncio.Queue(maxsize=100_000)` in-memory.
- Existe clase `adapters/secondary/redis/call_queue.py`, pero no se observo inyectada en `build_dispatcher()`.
- Redis existe como contenedor, pero el rate-limit de demo es in-memory y el dispatcher principal tambien es in-memory.

Retries:

- Existe `RetryManager` y tabla `contact_retry_schedule`.
- Existe `DeadLetterQueue` y tabla `dead_letter_queue`.
- No se observo que `build_dispatcher()` inyecte `retry_manager`, `event_bus` ni `dlq`; por tanto parecen codigo presente pero no activo en el flujo principal actual.

Idempotencia:

- `POST /api/campaigns/{campaign_id}/start` rechaza si ya hay dispatcher activo en memoria para ese campaign ID.
- `calls.conversation_id` es `UNIQUE`.
- El repositorio hace upsert por `id` y `ON CONFLICT (conversation_id) DO NOTHING` en algunas rutas.
- No se encontro idempotency key para `POST /api/demo/call`.
- No se encontro idempotency key para el outbound call de ElevenLabs.
- El adaptador evita retry en timeout para no duplicar llamadas.
- No se encontro uso de `mark_contact_attempted(...)`; `contacts.status` podria quedar `pending` aunque se dispare una llamada, lo que aumenta riesgo de duplicados al reanudar/reiniciar.

Modo sandbox / dry-run:

- No se encontro un modo dry-run real.
- `DEMO_ALLOW_OUT_OF_WINDOW` y `COMPLIANCE_BYPASS` no son sandbox; solo alteran compliance.
- `POST /api/demo/call` ejecuta una llamada real si esta configurado.

## 11. Datos sensibles detectados por nombre de variable

No se leyeron valores. Solo nombres referenciados por Compose/codigo:

- `ELEVENLABS_API_KEY`
- `ELEVENLABS_BASE_URL`
- `ELEVENLABS_WEBHOOK_SECRET`
- `DEMO_API_KEY`
- `DEMO_AGENT_ID`
- `DEMO_DDI_PHONE_NUMBER_ID`
- `FALLBACK_DDI_PHONE_NUMBER_ID`
- `FALLBACK_DDI_PHONE_NUMBER`
- `ASR_API_URL`
- `NUMBER_ROTATION_MODE`
- `DB_HOST`
- `DB_PORT`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`
- `REDIS_PASSWORD`
- `AUTH_JWT_SECRET`
- `AUTH_ADMIN_USER`
- `AUTH_ADMIN_PASSWORD`
- `AUTH_COOKIE_DOMAIN`
- `NEXTVOICE_JWT_SECRET`
- `SIP_DOMAIN`
- `SIP_USERNAME`
- `SIP_PASSWORD`
- `SIP_TRANSPORT`
- `SIP_PORT`
- `GCS_BUCKET_NAME`
- `GCS_PROJECT_ID`
- `GOOGLE_CLOUD_PRIVATE_KEY_ID`
- `GOOGLE_CLOUD_PRIVATE_KEY`
- `GOOGLE_CLOUD_CLIENT_EMAIL`
- `GOOGLE_CLOUD_CLIENT_ID`
- `SENTRY_DSN`
- `GRAFANA_ADMIN_USER`
- `GRAFANA_ADMIN_PASSWORD`
- `CORS_ALLOWED_ORIGINS`
- `COMPLIANCE_BYPASS`
- `COMPLIANCE_BYPASS_ACK`

Datos sensibles que el sistema puede almacenar:

- Telefonos reales en `contacts.phone`, `contacts.phone_e164`, `calls.phone_to`, `calls.ddi_number`, `ddis.phone_number`, `dead_letter_queue.phone`.
- `agent_id` y `phone_number_id` en `campaigns`, `calls`, `ddis` y configuracion.
- Transcripts en GCS si configurado.
- URLs GCS de audio/transcript en `calls`.
- `transcript_summary` en `calls`.
- `outcome_data` JSONB en `calls`, que actualmente puede incluir payload de webhook con `transcript`, `audio_url`, `audio_b64` y `metadata`.
- Auditoria demo guarda telefono hasheado (`phone_sha256`) y API key hasheada, no telefono claro.

## 12. Riesgos principales

1. `outcome_data` puede persistir payload post-call completo.  
   El caso de uso hace `outcome_data.update(webhook_payload)`. Si el webhook incluye `transcript`, `audio_url`, `audio_b64` o metadata sensible, puede quedar en Postgres ademas de GCS.

2. Telefonos reales se guardan en claro en varias tablas.  
   Esto puede ser aceptable por operacion, pero requiere politica explicita de retencion, cifrado, minimizacion y acceso.

3. Logs potencialmente imprimen telefonos.  
   El codigo loguea telefono en skips de compliance, errores de dispatch y DDI import failures. No se revisaron logs crudos para evitar PII.

4. Auth puede quedar deshabilitada si falta `AUTH_JWT_SECRET`.  
   El codigo retorna usuario `anonymous` cuando no hay auth config. No se verifico si el valor runtime existe.

5. Webhook puede aceptar payloads sin firma si falta `ELEVENLABS_WEBHOOK_SECRET`.  
   Esto esta en el codigo como modo dev. No se verifico si el valor runtime existe.

6. Rate-limit del demo es in-memory.  
   Se pierde con restart, no escala horizontalmente y no usa Redis actualmente.

7. No hay idempotency key para llamadas unitarias.  
   Un retry de cliente contra `POST /api/demo/call` puede duplicar llamadas.

8. Contactos posiblemente no se marcan como intentados.  
   `mark_contact_attempted` existe, pero no se encontro uso. Si `contacts.status` queda `pending`, reanudar/reiniciar puede redialear.

9. Dispatcher y cola son in-memory.  
   Un restart corta dispatchers activos. La DB conserva estados, pero no la ejecucion en curso.

10. Retry/DLQ existen pero no parecen activos.  
    Las tablas y clases existen, pero no se inyectan en `build_dispatcher()`.

11. No hay dry-run.  
    Cualquier integracion que llame demo/start dispara llamadas reales.

12. Dependencia fuerte de ElevenLabs.  
    El dial-out real depende de ElevenLabs SIP trunk; no se encontro proveedor alterno activo en el Dialer.

## 13. Recomendacion preliminar

Recomendacion: **C) Hibrido**, con `InternalDialerAdapter` como frontera obligatoria.

Razon:

- El Dialer actual ya encapsula piezas utiles: campanas, DDI rotation, compliance Colombia, ASR/AMD, GCS, webhooks post-call y UI operativa.
- Pero no conviene que Hyperion se acople directamente a las rutas actuales hasta corregir idempotencia, PII, auth/webhook guarantees y semantica de reintentos.
- Para llamadas unitarias controladas, Hyperion puede tener un driver ElevenLabs directo detras del mismo `InternalDialerAdapter`, siempre con idempotency key, auditoria, consentimiento, redaccion y contrato propio.
- Para campanas o DDI rotation, Hyperion deberia usar un driver `DialerCurrentAdapter` que hable con este Dialer, pero solo despues de hardening minimo.

Contrato recomendado para Hyperion:

```json
{
  "external_request_id": "<idempotency-key>",
  "tenant_id": "<tenant>",
  "mode": "single|campaign",
  "target": {
    "phone_e164": "<redacted>",
    "name": "<optional>",
    "country": "CO",
    "timezone": "<optional>"
  },
  "agent": {
    "provider": "elevenlabs",
    "agent_id": "<agent_id or logical alias>"
  },
  "caller_id": {
    "policy": "auto|fixed",
    "phone_number_id": "<optional>"
  },
  "dynamic_vars": {},
  "consent": {
    "granted": true,
    "source": "<source>",
    "captured_at": "<iso8601>"
  },
  "callback": {
    "url": "<internal callback or event bus topic>"
  }
}
```

Respuesta recomendada:

```json
{
  "internal_call_id": "<uuid>",
  "provider_conversation_id": "<optional>",
  "status": "accepted|initiated|failed",
  "idempotency_key": "<external_request_id>"
}
```

Hardening minimo antes de integrar Hyperion con el Dialer actual:

- Agregar idempotency key persistida para `POST /api/demo/call` y cualquier future single-call endpoint.
- No persistir `audio_b64`, transcript completo ni payload crudo en `outcome_data`; guardar solo referencias/metadata minimizada.
- Confirmar `AUTH_JWT_SECRET` y `ELEVENLABS_WEBHOOK_SECRET` obligatorios en prod.
- Mover demo rate-limit a Redis o proxy/WAF.
- Marcar contactos como attempted/processed de forma atomica.
- Aclarar si RetryManager/DLQ deben activarse o eliminarse del contrato.
- Definir endpoint interno estable para Hyperion, separado de endpoints publicos/demo/UI.

## 14. Que NO debe tocarse todavia

- No tocar `.env` ni `.env.bak_*`.
- No rotar secretos todavia sin plan de mantenimiento.
- No reiniciar `ia-dialer-api`, `ia-asr`, `ia-amd`, `ia-postgres`, `ia-redis`, Traefik ni Docker.
- No modificar `docker-compose.prod.yml`.
- No cambiar labels Traefik ni certificados.
- No llamar `POST /api/demo/call`.
- No llamar `POST /api/campaigns/{campaign_id}/start`.
- No llamar endpoints ElevenLabs de outbound.
- No importar/eliminar DDIs ni cambiar SIP trunks.
- No consultar ni copiar tablas con telefonos, transcripts, audio URLs o payloads.
- No copiar logs crudos.
- No subir a GitHub.
- No crear commits.
- No crear snapshots hasta que se decida estrategia de integracion y hardening.
