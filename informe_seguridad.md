# Informe de seguridad - CoopFuturo

Este informe esta preparado en espanol para lectura tecnica y ejecutiva. No contiene referencias a herramientas internas ni a identificadores del proceso de analisis.

## Alcance

- Tipo de evaluacion: revision estatica de repositorio
- Rutas incluidas: .
- Rutas excluidas: ninguna
- Estado de ejecucion: validacion estatica/local; no se hicieron llamadas reales a Meta, ElevenLabs, base de datos ni produccion.
- Valores secretos: redactados en evidencia y reportes generados.

## Resumen ejecutivo

- Hallazgos reportables: 16
- Severidades: criticos 2, altos 9, medios 5
- Confianza: alta 13, media 3
- Cobertura: completa

## Modelo de amenazas

El dashboard administra credenciales de WhatsApp y ElevenLabs, PII de leads, conversaciones, plantillas, campanas, webhooks y un script local de actualizacion. Los riesgos principales son falta de autenticacion/autorizacion, efectos laterales contra proveedores, webhooks suplantables, secretos en archivos, cargas de Excel no acotadas y TLS deshabilitado.

## Tabla de hallazgos

| ID | Severidad | Confianza | Titulo |
| --- | --- | --- | --- |
| cf-001 | critico | alta | GET /api/settings sin autenticacion devuelve credenciales de WhatsApp |
| cf-002 | critico | alta | POST /api/settings sin autenticacion sobrescribe la configuracion del proveedor de WhatsApp |
| cf-003 | alto | alta | Clave API de ElevenLabs hardcodeada en el actualizador del repositorio |
| cf-004 | alto | alta | Archivo .env poblado contiene credenciales de base de datos y ElevenLabs |
| cf-005 | alto | alta | Inicio de campana sin autenticacion dispara llamadas masivas de ElevenLabs |
| cf-006 | alto | alta | POST /api/chat sin autenticacion envia mensajes arbitrarios por WhatsApp |
| cf-007 | alto | alta | Webhook de ElevenLabs suplantable envia seguimientos por WhatsApp |
| cf-008 | alto | alta | GET /api/chat sin autenticacion expone PII y conversaciones |
| cf-009 | alto | alta | Carga de campanas sin autenticacion crea leads y campanas listas para salida |
| cf-010 | alto | alta | Creacion de plantillas sin autenticacion genera contenido aprobado para salida |
| cf-011 | alto | alta | GET /api/elevenlabs/resources sin autenticacion muta asignacion telefonica del proveedor |
| cf-012 | medio | media | Hojas de calculo de campana usan xlsx vulnerable y parseo sin limites |
| cf-013 | medio | alta | Webhook de WhatsApp acepta mensajes entrantes falsificados o repetidos |
| cf-014 | medio | alta | El actualizador de ElevenLabs deshabilita la verificacion TLS |
| cf-015 | medio | media | Endpoint de estado de WhatsApp sin autenticacion expone metadatos del proveedor |
| cf-016 | medio | media | Listado de campanas y plantillas sin autenticacion expone metadatos operativos |

## Detalle de hallazgos

## cf-001: GET /api/settings sin autenticacion devuelve credenciales de WhatsApp

- Severidad: critico
- Confianza: alta
- CWE: CWE-200, CWE-522, CWE-862

### Que significa

La ruta devuelve la configuracion de WhatsApp sin comprobar identidad ni permisos. La respuesta incluye campos de credenciales del modelo de base de datos. Si el dashboard esta expuesto, un atacante puede leer secretos del proveedor y abusar de la cuenta de WhatsApp.

### Rutas afectadas

- dashboard/src/app/api/settings/route.ts:4 (punto de entrada)
- dashboard/src/app/api/settings/route.ts:9 (respuesta con credenciales)
- dashboard/prisma/schema.prisma:11 (campo accessToken)
- dashboard/prisma/schema.prisma:14 (campo verifyToken)

### Ruta de ataque

1. Enviar GET /api/settings al API del dashboard sin credenciales.
2. La ruta lee la primera fila de WhatsAppConfig mediante Prisma.
3. La respuesta serializa la configuracion completa, incluidos campos de credenciales del proveedor.
4. Usar las credenciales expuestas para abusar de WhatsApp o manipular la verificacion del webhook.

### Remediacion recomendada

Exigir autorizacion de administrador, no serializar secretos en respuestas, mover tokens a almacenamiento de secretos y rotar las credenciales expuestas.

### Pruebas de remediacion

- GET /api/settings sin autenticacion devuelve 401 o 403.
- Las respuestas autorizadas no incluyen accessToken ni verifyToken.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/settings/route.ts:2`

Explicacion: evidencia de punto de entrada.

```typescript
2: import { prisma } from '@/lib/prisma';
3: 
4: export async function GET() {
5:   try {
6:     const config = await prisma.whatsAppConfig.findFirst({
```

### Evidencia: respuesta con credenciales

Archivo: `dashboard/src/app/api/settings/route.ts:7`

Explicacion: evidencia de respuesta con credenciales.

```typescript
7:       orderBy: { id: 'asc' }
8:     });
9:     return NextResponse.json({ config: config || {} });
10:   } catch (error) {
11:     console.error('Error fetching settings:', error);
```

### Evidencia: campo accessToken

Archivo: `dashboard/prisma/schema.prisma:9`

Explicacion: evidencia de campo accessToken.

```prisma
9: model WhatsAppConfig {
10:   id              Int      @id @default(1)
11:   accessToken     String
12:   phoneNumberId   String
13:   businessAccountId String
```

## cf-002: POST /api/settings sin autenticacion sobrescribe la configuracion del proveedor de WhatsApp

- Severidad: critico
- Confianza: alta
- CWE: CWE-862, CWE-284

### Que significa

La ruta acepta un cuerpo JSON y escribe tokens e identificadores del proveedor sin autenticacion. Un atacante puede reemplazar o romper la configuracion de WhatsApp y afectar envios o verificacion de webhooks.

### Rutas afectadas

- dashboard/src/app/api/settings/route.ts:16 (punto de entrada)
- dashboard/src/app/api/settings/route.ts:19 (campos de la solicitud)
- dashboard/src/app/api/settings/route.ts:24 (escritura update)
- dashboard/src/app/api/settings/route.ts:30 (escritura create)

### Ruta de ataque

1. Enviar POST /api/settings con identificadores y tokens controlados por el atacante.
2. La ruta parsea el JSON sin comprobar identidad ni permisos.
3. Prisma persiste accessToken, phoneNumberId, businessAccountId y verifyToken enviados por el atacante.
4. El dashboard usa luego esa configuracion alterada para envios y verificacion de webhooks.

### Remediacion recomendada

Restringir escrituras a administradores autenticados, agregar proteccion de sesion/CSRF donde aplique, auditar cambios y rotar credenciales afectadas.

### Pruebas de remediacion

- POST /api/settings sin autenticacion devuelve 401 o 403.
- Usuarios no administradores no pueden modificar campos de WhatsAppConfig.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/settings/route.ts:14`

Explicacion: evidencia de punto de entrada.

```typescript
14: }
15: 
16: export async function POST(req: Request) {
17:   try {
18:     const body = await req.json();
```

### Evidencia: campos de la solicitud

Archivo: `dashboard/src/app/api/settings/route.ts:17`

Explicacion: evidencia de campos de la solicitud.

```typescript
17:   try {
18:     const body = await req.json();
19:     const { accessToken, phoneNumberId, businessAccountId, verifyToken } = body;
20: 
21:     const existingConfig = await prisma.whatsAppConfig.findFirst();
```

### Evidencia: escritura update

Archivo: `dashboard/src/app/api/settings/route.ts:22`

Explicacion: evidencia de escritura update.

```typescript
22: 
23:     if (existingConfig) {
24:       await prisma.whatsAppConfig.update({
25:         where: { id: existingConfig.id },
26:         data: { accessToken, phoneNumberId, businessAccountId, verifyToken }
```

## cf-003: Clave API de ElevenLabs hardcodeada en el actualizador del repositorio

- Severidad: alto
- Confianza: alta
- CWE: CWE-798, CWE-522

### Que significa

El script update_agent.py contiene una clave de ElevenLabs en texto claro y la usa como xi-api-key. Si el repositorio o el script se comparte, esa credencial puede permitir lectura o cambios en el agente.

### Rutas afectadas

- update_agent.py:5 (secreto hardcodeado)
- update_agent.py:12 (header de autenticacion del proveedor)
- update_agent.py:78 (payload PATCH del agente)
- update_agent.py:81 (header de autenticacion del proveedor)

### Ruta de ataque

1. Obtener una copia del repositorio o del script.
2. Leer la clave literal de ElevenLabs en update_agent.py.
3. Usar la clave como xi-api-key contra ElevenLabs o mediante el flujo del script.
4. Leer o modificar el agente configurado si la clave sigue activa.

### Remediacion recomendada

Eliminar la clave literal, rotarla en ElevenLabs, cargarla desde variables de entorno o secret store local y activar secret scanning en CI/pre-commit.

### Pruebas de remediacion

- El secret scanner falla si detecta claves de proveedor versionadas.
- update_agent.py falla si falta ELEVENLABS_API_KEY en vez de usar una clave literal.

### Evidencia: secreto hardcodeado

Archivo: `update_agent.py:3`

Explicacion: evidencia de secreto hardcodeado.

```python
3: import ssl
4: 
5: API_KEY = <redacted>
6: AGENT_ID = "<redacted>"
7: VOICE_ID = "fUdicPhzpiarD8gGZKCO"
```

### Evidencia: header de autenticacion del proveedor

Archivo: `update_agent.py:10`

Explicacion: evidencia de header de autenticacion del proveedor.

```python
10: req = urllib.request.Request(
11:     f"https://api.elevenlabs.io/v1/convai/agents/{AGENT_ID}",
12:     headers = <redacted>
13: )
14: ctx = ssl.create_default_context()
```

### Evidencia: payload PATCH del agente

Archivo: `update_agent.py:76`

Explicacion: evidencia de payload PATCH del agente.

```python
76: }
77: 
78: req_patch = urllib.request.Request(
79:     f"https://api.elevenlabs.io/v1/convai/agents/{AGENT_ID}",
80:     data=json.dumps(patch_payload).encode('utf-8'),
```

## cf-004: Archivo .env poblado contiene credenciales de base de datos y ElevenLabs

- Severidad: alto
- Confianza: alta
- CWE: CWE-522, CWE-798

### Que significa

El copia contiene dashboard/.env con valores reales de DATABASE_URL y configuracion de ElevenLabs. Si ese archivo entra a repositorio, zip o entrega, expone credenciales de ejecucion.

### Rutas afectadas

- dashboard/.env:1 (credencial de base de datos)
- dashboard/.env:4 (clave API del proveedor)
- dashboard/.env:5 (ID de agente del proveedor)
- dashboard/.env:6 (ID telefonico del proveedor)

### Ruta de ataque

1. Obtener el copia o una copia que incluya dashboard/.env.
2. Leer DATABASE_URL y valores de ElevenLabs desde el archivo.
3. Usar esos valores contra la base de datos o APIs del proveedor si siguen activos.
4. Aprovechar los mismos secretos que usa el ejecucion del dashboard.

### Remediacion recomendada

Sacar dashboard/.env de repositorios y entregables, dejar solo .env.example, inyectar secretos desde el entorno y rotar las credenciales expuestas.

### Pruebas de remediacion

- El repositorio no contiene archivos .env poblados.
- La aplicacion arranca con secretos inyectados solo desde el entorno.

### Evidencia: credencial de base de datos

Archivo: `dashboard/.env:1`

Explicacion: evidencia de credencial de base de datos.

```text
1: DATABASE_URL=<redacted>
2: 
3: # ElevenLabs — Agente CoopFuturo exclusivo
```

### Evidencia: clave API del proveedor

Archivo: `dashboard/.env:2`

Explicacion: evidencia de clave API del proveedor.

```text
2: 
3: # ElevenLabs — Agente CoopFuturo exclusivo
4: ELEVENLABS_API_KEY=<redacted>
5: ELEVENLABS_AGENT_ID=<redacted>
6: ELEVENLABS_PHONE_NUMBER_ID=<redacted>
```

### Evidencia: ID de agente del proveedor

Archivo: `dashboard/.env:3`

Explicacion: evidencia de ID de agente del proveedor.

```text
3: # ElevenLabs — Agente CoopFuturo exclusivo
4: ELEVENLABS_API_KEY=<redacted>
5: ELEVENLABS_AGENT_ID=<redacted>
6: ELEVENLABS_PHONE_NUMBER_ID=<redacted>
```

## cf-005: Inicio de campana sin autenticacion dispara llamadas masivas de ElevenLabs

- Severidad: alto
- Confianza: alta
- CWE: CWE-862, CWE-770

### Que significa

POST /api/campaigns/{id}/start no verifica al usuario antes de activar la campana y llamar a cada lead pendiente mediante ElevenLabs. Esto puede generar gasto, llamadas no autorizadas y exposicion de datos.

### Rutas afectadas

- dashboard/src/app/api/campaigns/[id]/start/route.ts:5 (punto de entrada)
- dashboard/src/app/api/campaigns/[id]/start/route.ts:40 (mutacion de estado de campana)
- dashboard/src/app/api/campaigns/[id]/start/route.ts:49 (envio de llamada saliente)
- dashboard/src/lib/elevenlabs.ts:177 (llamada saliente al proveedor)

### Ruta de ataque

1. Enviar POST /api/campaigns/{id}/start para una campana existente.
2. La ruta obtiene la campana y leads pendientes sin autorizacion.
3. La ruta marca la campana como activa e itera por cada lead pendiente.
4. initiateOutboundCall envia solicitudes de llamada saliente a ElevenLabs para cada lead.

### Remediacion recomendada

Exigir autorizacion de operador, agregar idempotencia y limites de despacho, validar propiedad de campana y separar aprobacion de ejecucion real.

### Pruebas de remediacion

- Requests sin autenticacion para iniciar campanas devuelven 401 o 403.
- Requests repetidos no generan llamadas duplicadas.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/campaigns/[id]/start/route.ts:3`

Explicacion: evidencia de punto de entrada.

```typescript
3: import { initiateOutboundCall, COOPFUTURO_AGENT_ID } from '@/lib/elevenlabs';
4: 
5: export async function POST(
6:   _req: Request,
7:   { params }: { params: Promise<{ id: string }> }
```

### Evidencia: mutacion de estado de campana

Archivo: `dashboard/src/app/api/campaigns/[id]/start/route.ts:38`

Explicacion: evidencia de mutacion de estado de campana.

```typescript
38:     }
39: 
40:     await prisma.campaign.update({
41:       where: { id: campaignId },
42:       data: { status: 'RUNNING' },
```

### Evidencia: envio de llamada saliente

Archivo: `dashboard/src/app/api/campaigns/[id]/start/route.ts:47`

Explicacion: evidencia de envio de llamada saliente.

```typescript
47:     for (const lead of campaign.leads) {
48:       try {
49:         await initiateOutboundCall(
50:           campaign.agentId,
51:           lead.phone,
```

## cf-006: POST /api/chat sin autenticacion envia mensajes arbitrarios por WhatsApp

- Severidad: alto
- Confianza: alta
- CWE: CWE-862, CWE-284

### Que significa

POST /api/chat permite enviar texto y telefono elegidos por el atacante usando las credenciales del servidor contra Meta Graph. Falta autorizacion de operador y control del destinatario.

### Rutas afectadas

- dashboard/src/app/api/chat/route.ts:70 (punto de entrada)
- dashboard/src/app/api/chat/route.ts:72 (fuente de datos del request)
- dashboard/src/app/api/chat/route.ts:80 (envio al proveedor)
- dashboard/src/lib/whatsapp.ts:56 (POST a Meta Graph)
- dashboard/src/lib/whatsapp.ts:59 (autenticacion bearer)

### Ruta de ataque

1. Enviar POST /api/chat con telefono y texto elegidos por el atacante.
2. El API solo valida que los campos no esten vacios y normaliza el telefono.
3. sendTextMessage publica el mensaje en Meta Graph usando credenciales del servidor.
4. La base de datos registra el mensaje saliente falso como si fuera del flujo del operador.

### Remediacion recomendada

Exigir autorizacion de operador, limitar destinatarios a leads permitidos, aplicar rate limit y registrar auditoria de cada envio manual.

### Pruebas de remediacion

- POST /api/chat sin autenticacion devuelve 401 o 403.
- Los envios autorizados se limitan a leads permitidos y quedan auditados.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/chat/route.ts:68`

Explicacion: evidencia de punto de entrada.

```typescript
68: }
69: 
70: export async function POST(req: Request) {
71:   try {
72:     const body = await req.json();
```

### Evidencia: fuente de datos del request

Archivo: `dashboard/src/app/api/chat/route.ts:70`

Explicacion: evidencia de fuente de datos del request.

```typescript
70: export async function POST(req: Request) {
71:   try {
72:     const body = await req.json();
73:     const { phone, text } = body;
74: 
```

### Evidencia: envio al proveedor

Archivo: `dashboard/src/app/api/chat/route.ts:78`

Explicacion: evidencia de envio al proveedor.

```typescript
78: 
79:     const normalized = normalizePhone(phone);
80:     await sendTextMessage(normalized, text.trim());
81: 
82:     let message = {
```

## cf-007: Webhook de ElevenLabs suplantable envia seguimientos por WhatsApp

- Severidad: alto
- Confianza: alta
- CWE: CWE-345, CWE-862

### Que significa

El webhook de ElevenLabs acepta cuerpos sin firma, secreto compartido ni validacion de origen. Un atacante puede simular eventos y disparar mensajes de seguimiento por WhatsApp.

### Rutas afectadas

- dashboard/src/app/api/webhooks/elevenlabs/route.ts:44 (punto de entrada)
- dashboard/src/app/api/webhooks/elevenlabs/route.ts:47 (telefono desde el request)
- dashboard/src/app/api/webhooks/elevenlabs/route.ts:61 (envio de plantilla)
- dashboard/src/app/api/webhooks/elevenlabs/route.ts:64 (envio de texto)
- update_agent.py:45 (herramienta webhook sin header de autenticacion)

### Ruta de ataque

1. Enviar POST /api/webhooks/elevenlabs con telefono y datos de finalizacion de llamada.
2. El webhook acepta el JSON sin firma, secreto compartido ni validacion de origen.
3. El manejador elige plantilla o texto de WhatsApp segun el estado recibido.
4. El servidor envia un WhatsApp al telefono indicado usando sus credenciales de proveedor.

### Remediacion recomendada

Verificar firma o secreto compartido del webhook, rechazar eventos repetidos y vincular cada evento con llamadas/leads conocidos antes de enviar mensajes.

### Pruebas de remediacion

- Webhooks de ElevenLabs sin firma son rechazados.
- Repetir un evento valido no produce un segundo envio.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/webhooks/elevenlabs/route.ts:42`

Explicacion: evidencia de punto de entrada.

```typescript
42: }
43: 
44: export async function POST(req: Request) {
45:   try {
46:     const body = await req.json();
```

### Evidencia: telefono desde el request

Archivo: `dashboard/src/app/api/webhooks/elevenlabs/route.ts:45`

Explicacion: evidencia de telefono desde el request.

```typescript
45:   try {
46:     const body = await req.json();
47:     const phone_number = body.phone_number || body.phoneNumber;
48:     const name = body.name || 'Cliente';
49: 
```

### Evidencia: envio de plantilla

Archivo: `dashboard/src/app/api/webhooks/elevenlabs/route.ts:59`

Explicacion: evidencia de envio de plantilla.

```typescript
59:     if (template) {
60:       messageText = fillTemplateContent(template.content, [name, 'CoopFuturo']);
61:       await sendTemplateMessage(phone, template.name, template.language, [name, 'CoopFuturo']);
62:     } else {
63:       messageText = `Hola ${name}, te contactamos de CoopFuturo. Según lo acordado en nuestra llamada, aquí tienes la información de tu crédito pre-aprobado. ¿Tienes alguna duda?`;
```

## cf-008: GET /api/chat sin autenticacion expone PII y conversaciones

- Severidad: alto
- Confianza: alta
- CWE: CWE-200, CWE-862

### Que significa

GET /api/chat lista conversaciones o mensajes por telefono sin autenticacion. Las respuestas incluyen telefonos, nombres, texto de mensajes, fechas y estados.

### Rutas afectadas

- dashboard/src/app/api/chat/route.ts:5 (punto de entrada)
- dashboard/src/app/api/chat/route.ts:12 (consulta filtrada por telefono)
- dashboard/src/app/api/chat/route.ts:22 (respuesta de mensajes)
- dashboard/src/app/api/chat/route.ts:29 (consulta de todos los mensajes)
- dashboard/src/app/api/chat/route.ts:63 (respuesta de conversaciones)

### Ruta de ataque

1. Enviar GET /api/chat sin filtro para listar conversaciones o con phone para un hilo especifico.
2. La ruta consulta mensajes y leads con Prisma sin comprobar identidad.
3. La respuesta incluye telefonos, nombres, texto de mensajes, fechas, direcciones y estados.
4. El atacante obtiene historial de conversaciones y PII de leads.

### Remediacion recomendada

Exigir autenticacion, limitar consultas por rol/campana/lead permitido y minimizar campos devueltos al cliente.

### Pruebas de remediacion

- GET /api/chat sin autenticacion devuelve 401 o 403.
- Usuarios autorizados solo ven conversaciones dentro de su alcance.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/chat/route.ts:3`

Explicacion: evidencia de punto de entrada.

```typescript
3: import { normalizePhone, sendTextMessage } from '@/lib/whatsapp';
4: 
5: export async function GET(req: Request) {
6:   try {
7:     const { searchParams } = new URL(req.url);
```

### Evidencia: consulta filtrada por telefono

Archivo: `dashboard/src/app/api/chat/route.ts:10`

Explicacion: evidencia de consulta filtrada por telefono.

```typescript
10:     if (phone) {
11:       const normalized = normalizePhone(phone);
12:       const messages = await prisma.message.findMany({
13:         where: { phone: normalized },
14:         orderBy: { createdAt: 'asc' },
```

### Evidencia: respuesta de mensajes

Archivo: `dashboard/src/app/api/chat/route.ts:20`

Explicacion: evidencia de respuesta de mensajes.

```typescript
20:       });
21: 
22:       return NextResponse.json({
23:         phone: normalized,
24:         name: lead?.name || normalized,
```

## cf-009: Carga de campanas sin autenticacion crea leads y campanas listas para salida

- Severidad: alto
- Confianza: alta
- CWE: CWE-862, CWE-284

### Que significa

Las rutas de carga de campanas crean Campaign y Lead desde archivos subidos sin autenticar al usuario. Esto permite sembrar PII y registros listos para llamadas o mensajes posteriores.

### Rutas afectadas

- dashboard/src/app/api/campaigns/upload/route.ts:5 (punto de entrada de carga)
- dashboard/src/app/api/campaigns/upload/route.ts:26 (creacion de campana)
- dashboard/src/app/api/campaigns/upload/route.ts:44 (insercion masiva de leads)
- dashboard/src/app/api/campaigns/route.ts:21 (punto de entrada duplicado de creacion)
- dashboard/src/app/api/campaigns/route.ts:62 (insercion duplicada de leads)

### Ruta de ataque

1. Subir un workbook multipart a /api/campaigns/upload o /api/campaigns.
2. La ruta valida campos requeridos pero no autentica ni autoriza al caller.
3. Prisma crea Campaign y Lead desde datos del archivo controlado por el atacante.
4. El atacante siembra registros listos para llamadas o mensajes posteriores.

### Remediacion recomendada

Exigir autorizacion de gestor de campanas, validar alcance, dejar importaciones en estado pendiente y auditar origen del archivo.

### Pruebas de remediacion

- Cargas de campana sin autenticacion devuelven 401 o 403.
- Los leads subidos solo se crean despues de una aprobacion autorizada.

### Evidencia: punto de entrada de carga

Archivo: `dashboard/src/app/api/campaigns/upload/route.ts:3`

Explicacion: evidencia de punto de entrada de carga.

```typescript
3: import * as xlsx from 'xlsx';
4: 
5: export async function POST(req: Request) {
6:   try {
7:     const formData = await req.formData();
```

### Evidencia: creacion de campana

Archivo: `dashboard/src/app/api/campaigns/upload/route.ts:24`

Explicacion: evidencia de creacion de campana.

```typescript
24:     const rows = xlsx.utils.sheet_to_json<{ Nombre: string; Telefono: string }>(sheet);
25: 
26:     const campaign = await prisma.campaign.create({
27:       data: {
28:         name,
```

### Evidencia: insercion masiva de leads

Archivo: `dashboard/src/app/api/campaigns/upload/route.ts:42`

Explicacion: evidencia de insercion masiva de leads.

```typescript
42: 
43:     if (leadsData.length > 0) {
44:       await prisma.lead.createMany({ data: leadsData });
45:     }
46: 
```

## cf-010: Creacion de plantillas sin autenticacion genera contenido aprobado para salida

- Severidad: alto
- Confianza: alta
- CWE: CWE-862, CWE-840

### Que significa

POST /api/templates crea plantillas sin autenticacion y el modelo las deja aprobadas por defecto. Un atacante puede introducir contenido que luego se usa en flujos de salida.

### Rutas afectadas

- dashboard/src/app/api/templates/route.ts:16 (punto de entrada)
- dashboard/src/app/api/templates/route.ts:18 (datos de plantilla)
- dashboard/src/app/api/templates/route.ts:35 (creacion de plantilla)
- dashboard/prisma/schema.prisma:23 (aprobado por defecto)

### Ruta de ataque

1. Enviar POST /api/templates con nombre, idioma, categoria y contenido controlados.
2. La ruta solo valida orden de placeholders y no autentica al caller.
3. El modelo Template deja el estado en APPROVED por defecto.
4. El contenido aprobado por el atacante puede usarse en campanas salientes.

### Remediacion recomendada

Exigir autorizacion de administrador de plantillas, crear plantillas en estado pendiente y requerir aprobacion antes de uso.

### Pruebas de remediacion

- POST /api/templates sin autenticacion devuelve 401 o 403.
- Las plantillas nuevas no quedan APPROVED hasta revision autorizada.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/templates/route.ts:14`

Explicacion: evidencia de punto de entrada.

```typescript
14: }
15: 
16: export async function POST(req: Request) {
17:   try {
18:     const body = await req.json();
```

### Evidencia: datos de plantilla

Archivo: `dashboard/src/app/api/templates/route.ts:16`

Explicacion: evidencia de datos de plantilla.

```typescript
16: export async function POST(req: Request) {
17:   try {
18:     const body = await req.json();
19:     const { name, content, language } = body;
20: 
```

### Evidencia: creacion de plantilla

Archivo: `dashboard/src/app/api/templates/route.ts:33`

Explicacion: evidencia de creacion de plantilla.

```typescript
33:     }
34: 
35:     const template = await prisma.template.create({
36:       data: { name, content, language }
37:     });
```

## cf-011: GET /api/elevenlabs/resources sin autenticacion muta asignacion telefonica del proveedor

- Severidad: alto
- Confianza: alta
- CWE: CWE-862, CWE-749, CWE-284

### Que significa

Una ruta GET de recursos de ElevenLabs puede ejecutar PATCH para asignar telefono del proveedor. Una lectura no autenticada no debe tener efectos laterales sobre el proveedor.

### Rutas afectadas

- dashboard/src/app/api/elevenlabs/resources/route.ts:4 (punto de entrada)
- dashboard/src/app/api/elevenlabs/resources/route.ts:17 (consulta de recursos)
- dashboard/src/lib/elevenlabs.ts:97 (efecto lateral inseguro en GET)
- dashboard/src/lib/elevenlabs.ts:82 (PATCH de asignacion)
- dashboard/src/lib/elevenlabs.ts:69 (helper PATCH del proveedor)

### Ruta de ataque

1. Enviar GET /api/elevenlabs/resources o hacer que un navegador lo solicite.
2. La ruta no autoriza al caller antes de cargar recursos del proveedor.
3. ensureCoopFuturoPhoneAssigned puede ejecutar PATCH de asignacion telefonica desde esa lectura.
4. El atacante puede disparar cambios en el proveedor y ver metadatos de capacidad saliente.

### Remediacion recomendada

Hacer que GET sea solo lectura y mover cualquier cambio de asignacion a una accion POST autenticada y auditada.

### Pruebas de remediacion

- GET /api/elevenlabs/resources sin autenticacion devuelve 401 o solo metadatos de lectura.
- Cambios de asignacion telefonica requieren POST autenticado y auditoria.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/elevenlabs/resources/route.ts:2`

Explicacion: evidencia de punto de entrada.

```typescript
2: import { getCoopFuturoResources } from '@/lib/elevenlabs';
3: 
4: export async function GET() {
5:   try {
6:     if (!process.env.ELEVENLABS_API_KEY) {
```

### Evidencia: consulta de recursos

Archivo: `dashboard/src/app/api/elevenlabs/resources/route.ts:15`

Explicacion: evidencia de consulta de recursos.

```typescript
15:     }
16: 
17:     const resources = await getCoopFuturoResources();
18:     return NextResponse.json(resources);
19:   } catch (error) {
```

### Evidencia: efecto lateral inseguro en GET

Archivo: `dashboard/src/lib/elevenlabs.ts:95`

Explicacion: evidencia de efecto lateral inseguro en GET.

```typescript
95: 
96: export async function getCoopFuturoPhoneNumbers(): Promise<ElevenLabsPhoneNumber[]> {
97:   await ensureCoopFuturoPhoneAssigned();
98:   const numbers = await listPhoneNumbers();
99:   return numbers.filter(
```

## cf-012: Hojas de calculo de campana usan xlsx vulnerable y parseo sin limites

- Severidad: medio
- Confianza: media
- CWE: CWE-400, CWE-1321, CWE-1333

### Que significa

La aplicacion carga el archivo completo en memoria y lo parsea con xlsx 0.18.5 sin limites de tamano, hojas o filas. npm audit reporto avisos altos para xlsx.

### Rutas afectadas

- dashboard/package.json:20 (dependencia vulnerable)
- dashboard/src/app/api/campaigns/upload/route.ts:18 (archivo completo en buffer)
- dashboard/src/app/api/campaigns/upload/route.ts:21 (parser xlsx)
- dashboard/src/app/api/campaigns/upload/route.ts:24 (expansion de hoja)
- dashboard/src/app/api/campaigns/route.ts:34 (duplicate full file buffer)
- dashboard/src/app/api/campaigns/route.ts:38 (duplicate xlsx parser)

### Ruta de ataque

1. Subir un workbook controlado por el atacante a una ruta de importacion de campanas.
2. La ruta carga el archivo completo en memoria y lo pasa a xlsx.read.
3. La version instalada de xlsx tiene avisos altos y el codigo no limita tamano, hojas ni filas.
4. El servidor puede sufrir agotamiento de recursos, comportamiento inseguro del parser o escrituras masivas no deseadas.

### Remediacion recomendada

Autenticar cargas, limitar tamano/filas/hojas antes de parsear, reemplazar o actualizar xlsx, y parsear en un worker acotado.

### Pruebas de remediacion

- Archivos demasiado grandes o malformados se rechazan antes del parseo.
- npm audit --omit=dev ya no reporta avisos altos para xlsx.

### Evidencia: dependencia vulnerable

Archivo: `dashboard/package.json:18`

Explicacion: evidencia de dependencia vulnerable.

```json
18:     "react": "19.2.4",
19:     "react-dom": "19.2.4",
20:     "xlsx": "^0.18.5"
21:   },
22:   "devDependencies": {
```

### Evidencia: archivo completo en buffer

Archivo: `dashboard/src/app/api/campaigns/upload/route.ts:16`

Explicacion: evidencia de archivo completo en buffer.

```typescript
16:     }
17: 
18:     const arrayBuffer = await file.arrayBuffer();
19:     const buffer = Buffer.from(arrayBuffer);
20: 
```

### Evidencia: parser xlsx

Archivo: `dashboard/src/app/api/campaigns/upload/route.ts:19`

Explicacion: evidencia de parser xlsx.

```typescript
19:     const buffer = Buffer.from(arrayBuffer);
20: 
21:     const workbook = xlsx.read(buffer, { type: 'buffer' });
22:     const sheetName = workbook.SheetNames[0];
23:     const sheet = workbook.Sheets[sheetName];
```

## cf-013: Webhook de WhatsApp acepta mensajes entrantes falsificados o repetidos

- Severidad: medio
- Confianza: alta
- CWE: CWE-345, CWE-294, CWE-862

### Que significa

El webhook de WhatsApp no verifica firmas de Meta ni evita replay por ID de mensaje. Un atacante puede insertar mensajes entrantes falsos y confundir a operadores.

### Rutas afectadas

- dashboard/src/app/api/webhooks/whatsapp/route.ts:12 (punto de entrada)
- dashboard/src/app/api/webhooks/whatsapp/route.ts:16 (validacion solo del cuerpo)
- dashboard/src/app/api/webhooks/whatsapp/route.ts:28 (remitente falsificado)
- dashboard/src/app/api/webhooks/whatsapp/route.ts:36 (creacion de mensaje)

### Ruta de ataque

1. Enviar POST /api/webhooks/whatsapp con un objeto estilo WhatsApp fabricado.
2. La ruta solo revisa la forma del cuerpo y no verifica firmas de Meta ni IDs de replay.
3. El manejador extrae remitente/texto suministrados e inserta un Message entrante.
4. Los operadores pueden ver mensajes falsos o repetidos asociados a leads.

### Remediacion recomendada

Verificar firmas de Meta, deduplicar IDs de mensaje, rechazar replay y validar que el evento pertenece a numeros controlados.

### Pruebas de remediacion

- Webhooks WhatsApp sin firma son rechazados.
- IDs de mensaje duplicados no crean mensajes adicionales.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/webhooks/whatsapp/route.ts:10`

Explicacion: evidencia de punto de entrada.

```typescript
10: };
11: 
12: export async function POST(req: Request) {
13:   try {
14:     const body = await req.json();
```

### Evidencia: validacion solo del cuerpo

Archivo: `dashboard/src/app/api/webhooks/whatsapp/route.ts:14`

Explicacion: evidencia de validacion solo del cuerpo.

```typescript
14:     const body = await req.json();
15: 
16:     if (body.object !== 'whatsapp_business_account') {
17:       return NextResponse.json({ success: true }, { status: 200 });
18:     }
```

### Evidencia: remitente falsificado

Archivo: `dashboard/src/app/api/webhooks/whatsapp/route.ts:26`

Explicacion: evidencia de remitente falsificado.

```typescript
26:           if (msg.type !== 'text' || !msg.text?.body) continue;
27: 
28:           const phone = normalizePhone(msg.from);
29:           const text = msg.text.body;
30: 
```

## cf-014: El actualizador de ElevenLabs deshabilita la verificacion TLS

- Severidad: medio
- Confianza: alta
- CWE: CWE-295

### Que significa

update_agent.py desactiva check_hostname y CERT_NONE antes de hablar con ElevenLabs. En una red interceptable, un atacante podria robar la clave o manipular configuracion del agente.

### Rutas afectadas

- update_agent.py:14 (contexto TLS)
- update_agent.py:15 (verificacion de hostname deshabilitada)
- update_agent.py:16 (verificacion de certificado deshabilitada)
- update_agent.py:17 (GET al proveedor con TLS debilitado)
- update_agent.py:84 (PATCH al proveedor con TLS debilitado)

### Ruta de ataque

1. Esperar a que un operador ejecute update_agent.py en una red interceptable.
2. Aprovechar el contexto SSL del script con hostname y certificado deshabilitados.
3. Interceptar solicitudes que llevan xi-api-key o alterar respuestas GET/PATCH.
4. Robar la clave del proveedor o modificar trafico de configuracion del agente.

### Remediacion recomendada

Usar el contexto TLS por defecto, eliminar la desactivacion de validacion y fallar cerrado ante errores de certificado.

### Pruebas de remediacion

- update_agent.py usa el contexto SSL por defecto.
- Una prueba con certificado invalido falla en vez de continuar.

### Evidencia: contexto TLS

Archivo: `update_agent.py:12`

Explicacion: evidencia de contexto TLS.

```python
12:     headers = <redacted>
13: )
14: ctx = ssl.create_default_context()
15: ctx.check_hostname = False
16: ctx.verify_mode = ssl.CERT_NONE
```

### Evidencia: verificacion de hostname deshabilitada

Archivo: `update_agent.py:13`

Explicacion: evidencia de verificacion de hostname deshabilitada.

```python
13: )
14: ctx = ssl.create_default_context()
15: ctx.check_hostname = False
16: ctx.verify_mode = ssl.CERT_NONE
17: response = urllib.request.urlopen(req, context=ctx).read().decode('utf-8')
```

### Evidencia: verificacion de certificado deshabilitada

Archivo: `update_agent.py:14`

Explicacion: evidencia de verificacion de certificado deshabilitada.

```python
14: ctx = ssl.create_default_context()
15: ctx.check_hostname = False
16: ctx.verify_mode = ssl.CERT_NONE
17: response = urllib.request.urlopen(req, context=ctx).read().decode('utf-8')
18: agent_data = json.loads(response)
```

## cf-015: Endpoint de estado de WhatsApp sin autenticacion expone metadatos del proveedor

- Severidad: medio
- Confianza: media
- CWE: CWE-200, CWE-862

### Que significa

GET /api/whatsapp/status usa credenciales del servidor y devuelve estado o errores del proveedor sin autenticacion. Sirve como oraculo de metadatos y validez de credenciales.

### Rutas afectadas

- dashboard/src/app/api/whatsapp/status/route.ts:4 (punto de entrada)
- dashboard/src/app/api/whatsapp/status/route.ts:6 (consulta de estado)
- dashboard/src/lib/whatsapp.ts:153 (consulta de estado al proveedor)
- dashboard/src/lib/whatsapp.ts:159 (respuesta con metadatos del proveedor)
- dashboard/src/lib/whatsapp.ts:166 (respuesta de error del proveedor)

### Ruta de ataque

1. Enviar GET /api/whatsapp/status sin credenciales.
2. La ruta llama a Meta Graph con credenciales del servidor.
3. La respuesta puede exponer telefono visible, nombre verificado, validez de credenciales o errores del proveedor.
4. El atacante usa el endpoint como oraculo de estado y reconocimiento.

### Remediacion recomendada

Exigir autenticacion, devolver solo salud agregada, ocultar errores crudos del proveedor y aplicar rate limit.

### Pruebas de remediacion

- GET /api/whatsapp/status sin autenticacion devuelve 401 o 403.
- Respuestas autorizadas no incluyen errores crudos del proveedor.

### Evidencia: punto de entrada

Archivo: `dashboard/src/app/api/whatsapp/status/route.ts:2`

Explicacion: evidencia de punto de entrada.

```typescript
2: import { checkWhatsAppStatus } from '@/lib/whatsapp';
3: 
4: export async function GET() {
5:   try {
6:     const status = await checkWhatsAppStatus();
```

### Evidencia: consulta de estado

Archivo: `dashboard/src/app/api/whatsapp/status/route.ts:4`

Explicacion: evidencia de consulta de estado.

```typescript
4: export async function GET() {
5:   try {
6:     const status = await checkWhatsAppStatus();
7:     return NextResponse.json(status, { status: status.configured ? 200 : 503 });
8:   } catch (error) {
```

### Evidencia: consulta de estado al proveedor

Archivo: `dashboard/src/lib/whatsapp.ts:151`

Explicacion: evidencia de consulta de estado al proveedor.

```typescript
151: 
152:   try {
153:     const url = `https://graph.facebook.com/${GRAPH_API_VERSION}/${config.phoneNumberId}?fields=display_phone_number,verified_name`;
154:     const response = await fetch(url, {
155:       headers: { Authorization: `Bearer ${config.accessToken}` },
```

## cf-016: Listado de campanas y plantillas sin autenticacion expone metadatos operativos

- Severidad: medio
- Confianza: media
- CWE: CWE-200, CWE-862

### Que significa

GET /api/campaigns y GET /api/templates listan estados, IDs de proveedor, conteos y contenido sin autenticacion. Esta metadatos ayuda a reconocimiento y encadenamiento con rutas de mutacion.

### Rutas afectadas

- dashboard/src/app/api/campaigns/route.ts:5 (punto de entrada de listado de campanas)
- dashboard/src/app/api/campaigns/route.ts:7 (consulta de campanas)
- dashboard/src/app/api/campaigns/route.ts:14 (respuesta de campanas)
- dashboard/src/app/api/templates/route.ts:4 (punto de entrada de listado de plantillas)
- dashboard/src/app/api/templates/route.ts:9 (respuesta de plantillas)

### Ruta de ataque

1. Enviar GET /api/campaigns y GET /api/templates sin credenciales.
2. Las rutas consultan campanas y plantillas sin autorizacion del caller.
3. Las respuestas exponen estados, IDs de proveedor, conteos de leads, nombres/contenido/estado de plantillas.
4. El atacante usa la metadatos para reconocimiento y para encadenar contra rutas de mutacion sin autenticacion.

### Remediacion recomendada

Exigir autenticacion, filtrar resultados por rol/propiedad y minimizar IDs o detalles operativos no necesarios.

### Pruebas de remediacion

- GET /api/campaigns y /api/templates sin autenticacion devuelven 401 o 403.
- Usuarios autorizados solo reciben registros dentro de su alcance.

### Evidencia: punto de entrada de listado de campanas

Archivo: `dashboard/src/app/api/campaigns/route.ts:3`

Explicacion: evidencia de punto de entrada de listado de campanas.

```typescript
3: import * as xlsx from 'xlsx';
4: 
5: export async function GET() {
6:   try {
7:     const campaigns = await prisma.campaign.findMany({
```

### Evidencia: consulta de campanas

Archivo: `dashboard/src/app/api/campaigns/route.ts:5`

Explicacion: evidencia de consulta de campanas.

```typescript
5: export async function GET() {
6:   try {
7:     const campaigns = await prisma.campaign.findMany({
8:       include: {
9:         template: true,
```

### Evidencia: respuesta de campanas

Archivo: `dashboard/src/app/api/campaigns/route.ts:12`

Explicacion: evidencia de respuesta de campanas.

```typescript
12:       orderBy: { createdAt: 'desc' }
13:     });
14:     return NextResponse.json({ campaigns });
15:   } catch (error) {
16:     console.error('Error fetching campaigns:', error);
```

## Cobertura y limitaciones

- Inventario revisado: 272 rutas.
- Los artefactos generados de Next.js bajo dashboard/.next se cerraron como no aplicables porque se revisaron las fuentes equivalentes.
- No se realizaron llamadas en vivo a proveedores, base de datos ni produccion.
- La evidencia de secretos fue redactada.
