# Compose Surface

Archivo fuente revisado: `/opt/ia-calls/docker-compose.prod.yml`.

Se genero `config/docker-compose.sanitized.yml` con nombres de servicios, estructura y puertos internos, pero sin valores reales de variables de entorno.

Servicios relevantes:

- `dialer-api`: FastAPI/Uvicorn, puerto interno `8080`.
- `webapp`: Next.js, puerto interno `3000`.
- `amd`: servicio AMD, puerto interno `8000`.
- `asr`: servicio ASR/DDI rotation, puerto interno `8001`.
- `postgres`: Postgres, puerto interno `5432`.
- `redis`: Redis, puerto interno `6379`.
- `prometheus`: puerto interno `9090`.
- `grafana`: puerto interno `3000`.
- `traefik`: entrada conceptual HTTPS/HTTP.

No se leyo `.env` y no se copiaron valores productivos.
