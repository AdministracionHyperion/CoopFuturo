# Dialer AI Colombia — Sistema de Llamadas Outbound v2.0

Sistema de llamadas automatizadas de IA a escala masiva (1M+ llamadas/dia) usando
ElevenLabs Conversational AI + SIP Trunk (VoIPCentral), con arquitectura hexagonal,
ML adaptativo, compliance Ley 2300 Colombia, y GUI profesional.

Diseñado para operaciones de contactacion masiva en Colombia, garantizando
cumplimiento legal total con la Ley 2300 de 2023 "Dejen de Fregar".

---

## Tabla de Contenidos

1. [Que hace este sistema](#1-que-hace-este-sistema)
2. [Estructura del repositorio — 3 carpetas](#2-estructura-del-repositorio)
3. [Arquitectura del sistema](#3-arquitectura-del-sistema)
4. [Requisitos](#4-requisitos)
5. [Instalacion en maquina virgen Ubuntu 24.04](#5-instalacion-en-maquina-virgen)
6. [Configuracion (.env)](#6-configuracion)
7. [Compliance: Ley 2300 Colombia](#7-compliance-ley-2300)
8. [Sistema de reintentos inteligente](#8-sistema-de-reintentos)
9. [Gestion de DDIs y numeros SIP](#9-gestion-de-ddis)
10. [Sistema ML — Como aprende](#10-sistema-ml)
11. [Resiliencia y tolerancia a fallos](#11-resiliencia)
12. [API REST y Webhooks](#12-api-rest)
13. [GUI — Interfaz grafica](#13-gui)
14. [Monitoring y metricas](#14-monitoring)
15. [Testing y validacion](#15-testing)
16. [Recursos necesarios por maquina](#16-recursos)
17. [Alcance real del proyecto](#17-alcance)
18. [Troubleshooting](#18-troubleshooting)
19. [FAQ](#19-faq)
20. [Glosario](#20-glosario)
21. [Changelog](#21-changelog)

---

## 1. Que hace este sistema

Dialer AI Colombia es un motor de llamadas outbound que:

- Lanza hasta **1,000,000 de llamadas al dia** usando agentes de IA de ElevenLabs
- Cumple **100% con la Ley 2300 de 2023** de Colombia (horarios, festivos, limite semanal)
- Selecciona el **mejor DDI** para cada llamada via ASR con Thompson Sampling
- **Aprende automaticamente** los mejores horarios para llamar via ML
- **Reintenta automaticamente** si el contacto no contesta (4 intentos con logica inteligente)
- **Nunca pierde una llamada** fallida (Dead Letter Queue)
- Se recupera automaticamente de fallos (Circuit Breaker, Backpressure)
- Almacena audio y transcripts en Google Cloud Storage

**Capacidades verificadas (121 tests pasando):**
- 1,000 llamadas concurrentes en < 5 segundos (test de carga)
- Circuit breaker se activa al 15% error rate y se recupera en 30s
- Compliance Colombia: 0 llamadas en festivos, domingos o fuera de horario
- Reintentos: maximo 4 por contacto, maximo 2 por semana por numero

---

## 2. Estructura del repositorio

Este repositorio contiene 3 carpetas principales:

```
AntigueArchitecture/
├── Dialer/                    # Motor de llamadas (este README)
├── Asr-Api/                   # API de rotacion de DDIs (Thompson Sampling)
└── 11labs_Documentation/      # Documentacion de la API de ElevenLabs
```

### Dialer/ — Motor principal

```
Dialer/
├── core/                          # Dominio puro — CERO dependencias externas
│   ├── domain/entities/           # Call, Campaign, DDI, Agent, ScheduleSlot
│   ├── domain/value_objects/      # PhoneNumber (+57), CallStatus, TimeWindow
│   ├── domain/events/             # CallInitiated, CallAnswered, CallCompleted, CallFailed
│   ├── ports/outbound/            # ICallProvider, INumberRotation, ICallRepository, etc.
│   ├── ports/inbound/             # ICampaignService, ISchedulerService, IMLOptimizer
│   └── use_cases/                 # LaunchCampaign, RecordCallOutcome, ImportContacts, etc.
├── adapters/
│   ├── primary/gui/               # PyQt6 GUI (MainWindow, AppController)
│   ├── primary/api/               # FastAPI REST + Webhooks
│   └── secondary/
│       ├── elevenlabs/            # ElevenLabs SIP Trunk outbound calls
│       ├── asr/                   # ASR API — rotacion inteligente de DDIs
│       ├── postgres/              # PostgreSQL con failover y batch inserts
│       ├── gcs/                   # Google Cloud Storage (audio + transcripts)
│       └── redis/                 # Redis (cola + metricas)
├── infrastructure/
│   ├── engine/                    # CallDispatcher, RateLimiter, CircuitBreaker,
│   │                              # RetryManager, EventBus, DeadLetterQueue
│   ├── ml/                        # MLScheduler Colombia, PID Controller
│   ├── compliance/                # ColombiaComplianceValidator (Ley 2300)
│   └── monitoring/                # Health Check, Prometheus, Alertas
├── tests/                         # 121 tests (unit, integration, load)
├── scripts/                       # install.sh, seed_db.py, benchmark.py
├── docker/                        # Dockerfiles, prometheus, grafana
└── docker-compose.prod.yml
```

### Asr-Api/ — Servicio de rotacion de DDIs

Microservicio FastAPI que selecciona el mejor numero (DDI) para cada llamada usando
Thompson Sampling + scoring compuesto (anti-spam, geo, carga, reputacion).

- **Endpoint principal**: `POST /api/v1/asr/pool/get-phone-number`
- **Body**: `{ "agent_id": str, "region": str?, "destination_number": str? }`
- **Respuesta**: `{ "phone_number_id", "phone_number", "jitter_ms", "predicted_asr", ... }`

### 11labs_Documentation/ — Referencia API ElevenLabs

Documentacion OpenAPI de los endpoints de ElevenLabs Conversational AI:
outbound call, list agents, import phone number, get conversation, etc.

---

## 3. Arquitectura del sistema

```
                     ┌────────────────────────────────────────┐
                     │         DIALER AI COLOMBIA              │
                     │       (Arquitectura Hexagonal)          │
                     └────────────────────────────────────────┘
                                       │
           ┌───────────────────────────┼────────────────────────────┐
           │                           │                            │
 ┌─────────▼──────────┐    ┌──────────▼───────────┐    ┌───────────▼───────────┐
 │  PUERTOS PRIMARIOS  │    │    DOMINIO CORE      │    │  PUERTOS SECUNDARIOS  │
 ├────────────────────┤    ├──────────────────────┤    ├───────────────────────┤
 │ PyQt6 GUI          │───►│ CallDispatcher       │───►│ ElevenLabs API        │
 │ FastAPI REST       │    │ RetryManager         │    │ ASR API               │
 │ Webhook Receiver   │    │ ColombiaCompliance   │    │ PostgreSQL (failover) │
 └────────────────────┘    │ CircuitBreaker       │    │ Google Cloud Storage  │
                           │ EventBus / DLQ       │    │ Redis                 │
                           │ MLScheduler          │    └───────────────────────┘
                           └──────────────────────┘
```

**Flujo de una llamada:**
1. GUI/API crea campana y carga contactos
2. CallDispatcher consume contactos de la cola
3. ColombiaComplianceValidator verifica Ley 2300 (horario, festivo, limite semanal)
4. DNC Checker verifica que el numero no esta en lista de exclusion
5. ASR API selecciona el mejor DDI (Thompson Sampling)
6. Se respeta el `jitter_ms` del ASR (anti-burst)
7. ElevenLabs inicia la llamada via SIP trunk
8. Si no contesta: RetryManager programa reintento
9. Post-call: webhook recibe resultado, sube audio/transcript a GCS
10. ML registra features para reentrenamiento

---

## 4. Requisitos

### Hardware minimo (funcional)
| Recurso | Minimo | Recomendado (1M/dia) |
|---------|--------|---------------------|
| CPU | 4 cores | 16+ cores |
| RAM | 8 GB | 32-96 GB |
| Disco | 50 GB SSD | 200 GB+ NVMe |
| Red | 100 Mbps | 1 Gbps+ |
| OS | Ubuntu 22.04+ | Ubuntu 24.04 LTS |

### Software
- Python 3.11+
- Docker 24+ con Docker Compose v2
- Redis 7.2+
- PostgreSQL 15+ (externo, GCP)

### Servicios externos
| Servicio | Proposito |
|----------|-----------|
| ElevenLabs | Agentes IA y llamadas SIP |
| VoIPCentral | SIP trunk (sip.voipcentral.net) |
| ASR API | Rotacion inteligente de DDIs |
| Google Cloud Storage | Audio y transcripts |
| PostgreSQL GCP | Base de datos principal |

---

## 5. Instalacion en maquina virgen

### Paso a paso en Ubuntu 24.04

```bash
# 1. Actualizar sistema
sudo apt update && sudo apt upgrade -y

# 2. Instalar dependencias del sistema
sudo apt install -y docker.io docker-compose-v2 \
    python3.11 python3.11-venv python3-pip \
    postgresql-client redis-tools \
    libpq-dev gcc g++ git curl wget htop \
    libxcb-xinerama0 libxcb-cursor0 libglib2.0-0

# 3. Clonar repositorio
cd /opt
git clone https://github.com/IA-Calls/Dialer_Calls_Old_Verified.git dialer-system
cd dialer-system

# 4. Configurar variables de entorno
cp Dialer/.env.example Dialer/.env
nano Dialer/.env  # Editar con credenciales reales

# 5. Crear entorno virtual e instalar dependencias
cd Dialer
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 6. Inicializar base de datos
python scripts/seed_db.py

# 7. Ejecutar tests
PYTHONPATH=. pytest tests/ -v

# 8. Configurar Docker
sudo bash scripts/install.sh

# 9. Levantar servicios
docker compose -f docker-compose.prod.yml up -d

# 10. Verificar
curl http://localhost:8080/health
```

### Levantar el ASR API (en otra terminal)

```bash
cd /opt/dialer-system/Asr-Api
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 5000
```

### Abrir la GUI (requiere display X11)

```bash
cd /opt/dialer-system/Dialer
source venv/bin/activate
python gui/app.py
```

### Optimizaciones de kernel (produccion)

El script `install.sh` aplica automaticamente:
- `net.core.somaxconn = 65535`
- `net.ipv4.tcp_tw_reuse = 1`
- `fs.file-max = 2097152`
- `vm.swappiness = 10`
- Ulimits: 1M file descriptors

---

## 6. Configuracion

### Variables criticas del .env

| Variable | Descripcion | Valor por defecto |
|----------|-------------|-------------------|
| `ELEVENLABS_API_KEY` | API key ElevenLabs | (obligatorio) |
| `SIP_USERNAME` | Usuario SIP VoIPCentral | `[PHONE_REDACTED]` |
| `SIP_PASSWORD` | Password SIP | `fm.vrJ)k5H6-` |
| `SIP_DOMAIN` | Dominio SIP | `sip.voipcentral.net` |
| `SIP_TRANSPORT` | Protocolo SIP | `TCP` |
| `DB_HOST` | PostgreSQL primario | `35.193.249.24` |
| `DB_HOST_FALLBACK` | PostgreSQL fallback | `34.45.94.210` |
| `DEFAULT_CPS` | Calls/segundo base | `35` |
| `PEAK_CPS` | CPS maximo | `70` |
| `MAX_CONCURRENT_CALLS` | Workers simultaneos | `500` |
| `TARGET_DAILY_CALLS` | Meta diaria | `1000000` |
| `CIRCUIT_BREAKER_THRESHOLD` | Umbral error rate | `0.15` |
| `MAX_RETRIES_PER_CONTACT` | Reintentos por contacto | `4` |
| `MAX_CALLS_PER_WEEK_PER_NUMBER` | Limite semanal Ley 2300 | `2` |

---

## 7. Compliance: Ley 2300 Colombia

### Que es la Ley 2300 de 2023 "Dejen de Fregar"

Ley colombiana que regula las comunicaciones comerciales. Sanciones por la SIC
(Superintendencia de Industria y Comercio) pueden superar los 2,000 SMMLV.

### Horarios legales

| Dia | Permitido | Prohibido |
|-----|-----------|-----------|
| Lunes a Viernes | 7:00 AM - 7:00 PM COT | Antes de 7AM o despues de 7PM |
| Sabados | 8:00 AM - 3:00 PM COT | Antes de 8AM o despues de 3PM |
| Domingos | NUNCA | Todo el dia |
| Festivos | NUNCA | Todo el dia |

### Festivos Colombia 2025

Enero: 1, 6 | Marzo: 24 | Abril: 17, 18, 19 | Mayo: 1 | Junio: 2, 23, 30 |
Julio: 20 | Agosto: 7, 18 | Octubre: 13 | Noviembre: 3, 17 |
Diciembre: 8, 25

El sistema usa la libreria `holidays` de Python que incluye todos los festivos
colombianos (fijos y moviles) hasta 2030.

### Limite semanal: max 2 llamadas por numero

La Ley 2300 establece que no se puede contactar a una persona mas de 2 veces
por semana. El sistema verifica esto automaticamente antes de cada llamada
consultando la tabla `calls` en PostgreSQL.

### Como el sistema garantiza el compliance

1. `ColombiaComplianceValidator.is_callable_now()` se ejecuta ANTES de cada llamada
2. Si retorna `False`, la llamada se omite y se registra como `compliance_skip`
3. El validador verifica: horario, festivo, domingo, limite semanal
4. Los reintentos tambien pasan por el validador antes de ejecutarse
5. Todo queda registrado en la base de datos para auditoria

---

## 8. Sistema de reintentos

### Logica de reintentos por contacto no contestado

```
Intento 1 (original): Llamada normal
  ↓ No contesta
Reintento 1: INMEDIATO (mismo caller ID / DDI)
  ↓ No contesta
Reintento 2: A los 5 MINUTOS
  ↓ No contesta
Reintento 3: A las 3 HORAS operativas
  ↓ No contesta
Reintento 4: AL DIA SIGUIENTE a primera hora (7 AM L-V, 8 AM Sab)
  ↓ No contesta
→ Dead Letter Queue (revision manual)
```

### Restricciones

- **Maximo 4 intentos** por contacto (configurable via `MAX_RETRIES_PER_CONTACT`)
- **Maximo 2 llamadas por semana** por numero (Ley 2300)
- Cada reintento verifica la **ventana legal** antes de ejecutarse
- Si un reintento cae fuera de horario, se reprograma a la proxima ventana
- Un contacto que contesta queda marcado y NO recibe mas llamadas

### Dead Letter Queue (DLQ)

Las llamadas que agotan todos los reintentos o fallan por errores criticos van
a la DLQ para revision manual. La DLQ:
- Se almacena en Redis para velocidad
- Se persiste a PostgreSQL cada 5 minutos
- Tiene un limite de 100,000 items

---

## 9. Gestion de DDIs

### Cuantos DDIs necesitas (Colombia)

```
Horas operativas: 12h L-V, 7h Sab
Promedio: (12×5 + 7) / 6 = 11.2h/dia efectivos
Segundos por DDI/dia: 11.2 × 3600 = 40,320
Duracion promedio por intento: 42 seg

DDIs = (Meta_diaria × 42) / 40,320

Ejemplos:
  100,000 calls/dia  →  105 DDIs minimo →   210 recomendados
  500,000 calls/dia  →  521 DDIs minimo → 1,042 recomendados
1,000,000 calls/dia  → 1,042 DDIs minimo → 2,083 recomendados
```

### Agregar un numero SIP de VoIPCentral

**Via GUI:**
1. Abrir tab "DDIs / Numeros"
2. Click "Agregar Numero SIP"
3. Ingresar numero E.164 y label
4. El sistema usa la config VoIPCentral del .env automaticamente

**La configuracion SIP que se envia a ElevenLabs:**
```json
{
  "outbound_trunk_config": {
    "address": "sip.voipcentral.net:5060",
    "transport": "tcp",
    "credentials": {
      "username": "[PHONE_REDACTED]",
      "password": "fm.vrJ)k5H6-"
    }
  },
  "inbound_trunk_config": {
    "address": "sip.voipcentral.net:5060",
    "transport": "tcp",
    "credentials": {
      "username": "[PHONE_REDACTED]",
      "password": "fm.vrJ)k5H6-"
    }
  }
}
```

---

## 10. Sistema ML

### Baseline Colombia (sin datos historicos)

El scheduler tiene un baseline de contactacion investigado para Colombia:
- **Martes y Miercoles**: mejor contactacion (peak 15-17h, hasta 70 CPS)
- **Lunes**: arranque lento, mejora despues de las 10h
- **Viernes**: buena manana, cae en la tarde
- **Sabado**: 9-12h buena contactacion

### Modelo ML

- **Algoritmo**: HistGradientBoostingRegressor (10x mas rapido que GBR clasico)
- **Features**: hora, dia, mes, contact rate reciente, duracion, voicemail rate, etc.
- **Reentrenamiento**: cada 6 horas con datos de las ultimas 24h
- **Fallback**: si no hay modelo entrenado, usa baseline Colombia

### PID Controller adaptativo

Complementa el ML con un controlador PID que:
- Calcula el CPS necesario para completar la meta antes del cierre
- Reduce automaticamente si el error rate sube (>20% = -30%, >10% = -10%)
- Rango: minimo 5 CPS, maximo 70 CPS

---

## 11. Resiliencia

### Circuit Breaker
- Umbral: 15% error rate en ventana deslizante de 100 llamadas
- Recovery: 30 segundos, luego 5 llamadas de prueba (half-open)
- Si ElevenLabs tiene problemas, el sistema para automaticamente

### Rate Limiter (Token Bucket)
- CPS exacto controlado por ML o manual
- Reconfigurable en caliente sin restart

### Backpressure
- Queue max: 50,000 contactos
- High watermark: 80% -> frena produccion
- Previene out-of-memory

### DB Failover
- Primary: 35.193.249.24 (timeout 3s)
- Fallback automatico: 34.45.94.210
- Batch inserts: 500 items, flush cada 2s

### Dead Letter Queue
- Llamadas fallidas definitivamente van a DLQ
- Redis para velocidad, PostgreSQL para persistencia
- 0 llamadas perdidas silenciosamente

---

## 12. API REST

Dos familias de endpoints, con propositos distintos:

| Familia | Uso | Auth |
|---------|-----|------|
| `/api/campaigns/*` | Campanas masivas (miles de llamadas simultaneas) | JWT (admin) |
| `/api/demo/call` | Demo publica de **una** llamada desde tu web | API key por header |

### 12.1 Campanas (flujo admin)

| Metodo | Ruta | Descripcion |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/health/ready` | Readiness (DB + AMD) |
| GET | `/docs` | OpenAPI / Swagger UI |
| POST | `/api/auth/login` | Obtener JWT (admin) |
| GET | `/api/campaigns/` | Listar campanas |
| POST | `/api/campaigns/` | Crear campana |
| POST | `/api/campaigns/{id}/contacts` | Subir CSV/XLSX de contactos |
| POST | `/api/campaigns/{id}/start` | Iniciar/reanudar dispatcher |
| POST | `/api/campaigns/{id}/pause` | Pausar campana activa |
| POST | `/api/campaigns/{id}/stop` | Detener dispatcher (sin cancelar) |
| POST | `/api/campaigns/{id}/cancel` | Cancelar (terminal) |
| GET | `/api/campaigns/stats` | Stats en tiempo real |
| POST | `/webhooks/call-completed` | Webhook post-llamada (ElevenLabs) |

Todas las `/api/*` requieren `Authorization: Bearer <JWT>` salvo las del prefijo `/api/demo/` y los webhooks.

### 12.2 Endpoint de demo publico — `POST /api/demo/call`

Pensado para un formulario en tu landing del tipo _"Ingresa tu numero y te llamamos ahora"_. Cada request dispara **una sola** llamada saliente y queda auditado en la tabla `demo_calls_audit`.

```bash
curl -sS -X POST https://<api-host>/api/demo/call \
  -H "Content-Type: application/json" \
  -H "X-Demo-Api-Key: $DEMO_API_KEY" \
  -d '{
    "phone": "[PHONE_REDACTED]",
    "consent": true,
    "dynamic_vars": {"nombre": "Juan"}
  }'
# => 202 {"call_id":"...","conversation_id":"conv_...","status":"initiated"}
```

Caracteristicas:

- **Auth**: `X-Demo-Api-Key` (env `DEMO_API_KEY`, comparacion constant-time).
- **Solo Colombia**: el schema rechaza numeros que no empiecen con `+57` (422).
- **Consent obligatorio**: `consent: true` o 400.
- **Compliance Ley 2300**: respetada por default; bypass solo con `DEMO_ALLOW_OUT_OF_WINDOW=true` en el server. Este flag es **independiente** del `COMPLIANCE_BYPASS` global de las campanas.
- **Rate limit**: in-memory por proceso, `DEMO_RATE_LIMIT_PER_HOUR_IP` (default 3) y `DEMO_RATE_LIMIT_PER_HOUR_KEY` (default 50). Si se escala a multiples instancias, mover a Redis.
- **Auditoria**: cada request inserta una fila en `demo_calls_audit` con `client_ip`, `phone_sha256`, `api_key_hash`, `consent`, `status`, `reject_reason`, `conversation_id`.

Documento completo para integradores: ver `DEMO_ENDPOINT.md` en la raiz del repo (ejemplos HTML + JS + troubleshooting).

### 12.3 Flags de compliance

Hay dos switches independientes que el operador puede prender/apagar via `.env`:

| Flag | Alcance | Valor seguro default |
|------|---------|----------------------|
| `COMPLIANCE_BYPASS` + `COMPLIANCE_BYPASS_ACK` | Campanas (dispatcher global) | `false` |
| `DEMO_ALLOW_OUT_OF_WINDOW` | Solo `/api/demo/call` | `false` |

Por diseno `COMPLIANCE_BYPASS=true` requiere ademas `COMPLIANCE_BYPASS_ACK=true` en produccion; sin el ACK, la app se niega a arrancar. Cada `build_dispatcher()` imprime un banner `CRITICAL` cuando el bypass global esta ON.

### 12.4 Rotacion de numeros (DDI rotation)

El dispatcher pide el DDI optimo al ASR microservice en cada llamada. Si el ASR no esta desplegado:

- Setear `NUMBER_ROTATION_MODE=static` (o dejar `ASR_API_URL=` vacio) y definir `FALLBACK_DDI_PHONE_NUMBER_ID` + `FALLBACK_DDI_PHONE_NUMBER` en `.env`.
- El adaptador `StaticNumberRotationAdapter` (`adapters/secondary/asr/static_number_rotation.py`) devuelve siempre el mismo DDI — util para demos o despliegues con un solo numero.

### Configurar webhook en ElevenLabs

URL: `https://<api-host>/webhooks/call-completed`
Secret: setear `ELEVENLABS_WEBHOOK_SECRET` en `.env` para activar verificacion HMAC; si esta vacio el endpoint acepta requests sin firma y solo imprime un warning.

---

## 13. GUI

La GUI PyQt6 tiene 5 tabs:

1. **Campana**: seleccionar agente, cargar contactos, iniciar/pausar/detener, KPIs en tiempo real
2. **Scheduler ML**: visualizar CPS por hora, forzar reentrenamiento
3. **DDIs**: agregar numeros SIP, sincronizar desde ElevenLabs
4. **Analytics**: estadisticas de campanas
5. **Configuracion**: conexion DB, parametros del motor

---

## 14. Monitoring

- **Grafana**: http://localhost:3000 (admin/dialer2024)
- **Prometheus**: http://localhost:9090
- Metricas: calls_initiated, calls_answered, calls_failed, active_calls, current_cps, queue_depth

---

## 15. Testing

### Ejecutar tests

```bash
cd Dialer
PYTHONPATH=. pytest tests/ -v             # Todos (121 tests)
PYTHONPATH=. pytest tests/unit/ -v        # Unitarios
PYTHONPATH=. pytest tests/integration/ -v # Integracion
PYTHONPATH=. pytest tests/load/ -v        # Carga
```

### Resultados actuales

```
121 passed in 6.55s

Cobertura por area:
- Entidades y VOs: 37 tests
- Compliance Colombia: 31 tests (horarios, festivos, limite semanal)
- Circuit Breaker: 8 tests
- Backpressure: 5 tests
- Rate Limiter: 5 tests
- ML Scheduler: 6 tests
- Event Bus: 7 tests
- Retry Manager: 6 tests
- Integracion (mocks): 3 tests
- Carga (throughput): 5 tests
- Dead Letter Queue: incluido en integracion
```

---

## 16. Recursos necesarios por maquina

### Para 100K llamadas/dia
- CPU: 4 cores
- RAM: 8 GB
- Redis: 1 GB
- Disco: 50 GB SSD
- DDIs: ~210

### Para 500K llamadas/dia
- CPU: 8 cores
- RAM: 16 GB
- Redis: 2 GB
- Disco: 100 GB SSD
- DDIs: ~1,042

### Para 1M llamadas/dia (recomendado: Contabo 96GB)
- CPU: 16+ cores
- RAM: 32-96 GB
- Redis: 4 GB
- Disco: 200 GB NVMe
- DDIs: ~2,083
- Workers Docker: 8 replicas

### Para 10M llamadas/dia
- Cluster de 5-10 servidores
- Load balancer
- DDIs: ~20,000+
- Redis cluster
- PostgreSQL replicas

---

## 17. Alcance real del proyecto

### Que HACE este sistema
- Lanza llamadas masivas via ElevenLabs + SIP trunk
- Cumple Ley 2300 Colombia automaticamente
- Reintenta contactos no contestados inteligentemente
- Aprende mejores horarios via ML
- Registra audio y transcripts en GCS
- Se recupera de fallos automaticamente

### Que NO hace este sistema
- No es un call center con agentes humanos
- No genera los agentes de IA (eso se hace en ElevenLabs dashboard)
- No gestiona facturacion ni pagos
- No hace llamadas entrantes (solo salientes)
- No reemplaza al ASR API (lo consume como servicio separado)
- No incluye CRM ni gestion de clientes

---

## 18. Troubleshooting

### "Circuit breaker se abre constantemente"
- Verificar API key ElevenLabs valida
- Verificar DDIs activos
- Reducir CPS: `python scripts/set_cps.py --cps 20`
- Revisar logs: `docker compose logs dialer-engine | grep "429\|error"`

### "ASR API no responde"
```bash
curl http://localhost:5000/health
curl -X POST http://localhost:5000/api/v1/asr/pool/get-phone-number \
  -H "Content-Type: application/json" \
  -d '{"agent_id": "test"}'
```

### "La GUI no abre"
```bash
python -c "from PyQt6.QtWidgets import QApplication; print('OK')"
sudo apt install libxcb-xinerama0 libxcb-cursor0  # Si falla
```

### "Error de conexion a DB"
```bash
pg_isready -h 35.193.249.24 -p 5432
python scripts/seed_db.py
```

### "Llamadas no salen"
- Verificar que hay DDIs registrados en ElevenLabs
- Verificar que es horario legal Colombia (7-19h L-V)
- Verificar que el agente esta configurado correctamente
- Revisar DLQ: `curl http://localhost:8080/api/campaigns/stats`

### "Contacto recibe demasiadas llamadas"
- El sistema limita a 2 por semana automaticamente
- Verificar en DB: `SELECT COUNT(*) FROM calls WHERE phone_to='...' AND initiated_at >= date_trunc('week', NOW())`

### "El ML no mejora los horarios"
- Necesita minimo 1,000 muestras para reentrenar
- Forzar reentrenamiento: Tab "Scheduler ML" -> "Forzar Reentrenamiento"
- Verificar que hay datos en `call_ml_features`

### "Docker no levanta"
```bash
docker compose -f docker-compose.prod.yml config  # Validar YAML
docker compose -f docker-compose.prod.yml up -d
docker compose logs --tail=50
```

---

## 19. FAQ

**P: Cuantas llamadas puede manejar una instancia?**
R: Una instancia con 500 workers mantiene ~35 CPS promedio (pico 70). Para 1M/dia en Colombia (12h operativas), 4 workers son suficientes.

**P: Puedo usar sin ML?**
R: Si. Desactiva "Auto ML Scheduler" en la GUI y configura CPS manual.

**P: El sistema funciona fuera de Colombia?**
R: Esta optimizado para Colombia (Ley 2300, timezone COT, festivos). Para otros paises, hay que crear un nuevo ComplianceValidator.

**P: Como escalar a 10M llamadas/dia?**
R: Aumentar replicas Docker, agregar DDIs (~20,000), usar load balancer, cluster Redis.

**P: Donde se guardan los audios?**
R: Google Cloud Storage (bucket: next-voice-documents). Retencion: 30 dias audio, 90 dias transcripts.

**P: Que pasa si ElevenLabs se cae?**
R: El circuit breaker detiene las llamadas. Cuando se recupera, el sistema retoma automaticamente.

**P: Que pasa si un contacto esta en la lista DNC?**
R: Se omite automaticamente y se registra como `dnc_skip`.

---

## 20. Glosario

| Termino | Significado |
|---------|-------------|
| **DDI** | Direct Dial-In: numero telefonico registrado en ElevenLabs |
| **CPS** | Calls Per Second: llamadas por segundo |
| **ASR** | Answer Seizure Ratio: tasa de llamadas contestadas |
| **SIP** | Session Initiation Protocol: protocolo de telefonia |
| **DLQ** | Dead Letter Queue: cola de llamadas fallidas |
| **DNC** | Do Not Call: lista de numeros excluidos |
| **COT** | Colombia Time: UTC-5, sin horario de verano |
| **Ley 2300** | "Dejen de Fregar": ley colombiana que regula llamadas comerciales |
| **Circuit Breaker** | Patron que detiene llamadas cuando hay muchos errores |
| **Thompson Sampling** | Algoritmo probabilistico para seleccion de DDIs |

---

## 21. Changelog

### v2.1.0 (2026-04-23) — Deploy Contabo + Demo publico
- **Nuevo endpoint publico** `POST /api/demo/call` para formularios de landing (ver `DEMO_ENDPOINT.md`)
- Auth por `X-Demo-Api-Key`, rate limit in-memory, auditoria en tabla `demo_calls_audit`
- Flag `DEMO_ALLOW_OUT_OF_WINDOW` independiente del bypass de campanas
- **Rotador estatico de DDIs** (`StaticNumberRotationAdapter`) para despliegues sin ASR microservice
- **Doble opt-in** para bypass Ley 2300 en produccion: `COMPLIANCE_BYPASS` + `COMPLIANCE_BYPASS_ACK`; banner CRITICAL al arrancar
- Docker compose endurecido: Traefik v3.5, entrypoint interno para ping, middlewares en el router correcto, healthchecks sobre 127.0.0.1
- Fix login: orden de parametros compatible con slowapi (flag `AUTH_DISABLE_RATE_LIMIT` como escape)
- Deploy real en Contabo VPS 144.91.100.31 con Let's Encrypt — detalles en `DEPLOY.md` Appendix A

### v2.0.0 (2026-04-16) — Dialer Colombia
- Compliance TCPA (USA) reemplazado por **Ley 2300 Colombia**
- API key ElevenLabs actualizada
- SIP credentials VoIPCentral integradas
- **Sistema de reintentos** inteligente (4 intentos, respeta ventana legal)
- **Dead Letter Queue** para cero perdida de llamadas
- **Event Bus** para desacoplamiento total
- ML scheduler con **baseline Colombia** (martes-miercoles peak)
- PID controller adaptativo para CPS
- Soporte numeros **+57** Colombia
- 121 tests pasando (compliance, retry, event bus, carga)
- README 500+ lineas con documentacion completa

### v1.0.0 — Release inicial (USA/TCPA)
- Motor de llamadas con arquitectura hexagonal
- Compliance TCPA USA
- ML scheduler con horarios USA
- GUI PyQt6
- 82 tests

---

## Licencia

Propiedad privada — IA-Calls. Todos los derechos reservados.
