# Dialer Architecture

Runtime:

- Python.
- FastAPI como framework HTTP.
- Uvicorn como servidor ASGI.
- Docker Compose como mecanismo de ejecucion.

Raiz operativa:

- `/opt/ia-calls`

Codigo principal:

- `/opt/ia-calls/Dialer_Calls_Old_Verified-main/Dialer_Calls_Old_Verified-main/Dialer`

Servicio principal:

- `ia-dialer-api` / `dialer-api`
- Puerto interno: `8080`

Servicios del stack:

- `dialer-api`: API y dispatcher.
- `webapp`: superficie UI/proxy demo.
- `amd`: clasificacion answer-machine.
- `asr`: seleccion de DDI / feedback de outcomes.
- `postgres`: estado de campanas, contactos, llamadas y DDIs.
- `redis`: infraestructura disponible; no se debe asumir cola durable principal sin validar implementacion.
- `prometheus` / `grafana`: observabilidad.
- `traefik`: entrada conceptual HTTPS con router para API.

Arquitectura de codigo:

- `adapters/primary/api`: rutas FastAPI y schemas.
- `adapters/secondary/elevenlabs`: proveedor de llamadas y catalogos ElevenLabs.
- `adapters/secondary/postgres`: repositorios DB.
- `adapters/secondary/asr`: rotacion DDI via ASR o fallback estatico.
- `adapters/secondary/gcs`: almacenamiento conceptual de audio/transcript.
- `infrastructure/engine`: dispatcher, rate limiter, backpressure, circuit breaker.
- `core/use_cases`: casos de uso de campanas, outcomes y schedule.

Este export no contiene secretos ni datos productivos.
