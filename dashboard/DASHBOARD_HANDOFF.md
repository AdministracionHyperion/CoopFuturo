# CoopFuturo CRM dashboard handoff

## Estado actual

- La app usa Next.js y Prisma en `src/app` y `src/lib`.
- El resumen principal consume `/api/dashboard/overview`.
- ElevenLabs esta conectado en modo lectura usando `ELEVENLABS_API_KEY`, `ELEVENLABS_AGENT_ID` y `ELEVENLABS_PHONE_NUMBER_ID`.
- Las llamadas reales estan bloqueadas salvo que `ELEVENLABS_PROVIDER_EGRESS_ENABLED` y `ELEVENLABS_LIVE_CALLS_ENABLED` sean `"true"`.
- WhatsApp esta preparado, pero el envio real esta bloqueado salvo que `WHATSAPP_SEND_ENABLED` sea `"true"`.
- La pantalla `/settings` no devuelve tokens guardados al navegador; solo muestra si existen.

## Endpoints utiles para UI

- `GET /api/dashboard/overview`: KPIs CRM, estado ElevenLabs y estado WhatsApp.
- `GET /api/elevenlabs/resources`: inventario seguro de agentes, numeros y bloqueos.
- `GET /api/whatsapp/status`: configuracion/conectividad de Meta WhatsApp.
- `GET /api/campaigns`: lista de campanas con conteo de leads.
- `POST /api/campaigns/upload`: crea campana desde archivo con columnas `Nombre` y `Telefono`; los IDs de proveedor salen del servidor.
- `POST /api/campaigns/:id/start`: bloqueado por defecto; solo inicia llamadas si los flags de ElevenLabs estan activos.

## KPIs ya disponibles

- Campanas totales.
- Leads totales.
- Leads pendientes.
- Leads llamados.
- Leads fallidos.
- Mensajes totales.
- Mensajes outbound.
- Mensajes inbound.
- Tasa de contacto.
- Tasa de fallo.
- Actividad reciente.
- Campanas recientes.
- Estado del agente CoopFuturo: idioma, modelo, prompt, primer mensaje, tools, knowledge base, workflow.
- Estado de telefonia ElevenLabs: numeros totales, numeros outbound, bloqueos y readiness.
- Estado WhatsApp: configurado, conectado, fuente y envio habilitado/bloqueado.

## Pendiente antes de produccion

- Confirmar esquema final de KPIs con operaciones.
- Definir autenticacion y roles del dashboard.
- Conectar base PostgreSQL real.
- Activar Meta WhatsApp solo con credenciales oficiales y aprobacion.
- Activar llamadas reales solo con aprobacion explicita y flags dobles.
