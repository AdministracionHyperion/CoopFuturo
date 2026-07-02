# CoopFuturo

Scalable public monorepo for the CoopFuturo PULSO pilot: CRM dashboard, dialer orchestration, ElevenLabs post-call webhooks, WhatsApp handoff adapters, contracts, and VPS deployment assets.

## Repository layout

```text
apps/dashboard              Next.js CRM (asesores), panel admin y APIs
services/dialer             FastAPI dialer (preflight y dispatch)
services/dialer-neutral-service  Dialer legacy / ElevenLabs (Hyperion)
services/whatsapp-rpa       WhatsApp Web RPA adapter (disabled by default)
packages/contracts          Shared TypeScript contracts and validation
infra                       Docker Compose, Caddy, DB bootstrap, Supabase SQL
docs                        Architecture, security, and pilot runbooks
scripts                     Repo hygiene tooling
```

## Desarrollo local — CRM y login

Desde la raíz del monorepo:

```powershell
npm ci
npm run db:generate -w @coopfuturo/dashboard
npm run dev -w @coopfuturo/dashboard
```

Abrir [http://localhost:3000](http://localhost:3000).

Variables: copiar `infra/env/.env.example` o usar `.env.local` en `apps/dashboard/` (ver `infra/supabase/README.md` para Supabase Auth).

Rutas principales:

- `/login` — acceso asesores
- `/crm` — bandeja, mis clientes, conversaciones
- `/dashboard/*` — panel administrativo (embudo, operativo, etc.)

## Safety model

This repository is public. It must not contain provider credentials, raw DDI inventories, customer data, local session files, `.env` files, or provider account identifiers.

Real provider actions are fail-closed. Calls, WhatsApp sends, provider egress, and WhatsApp RPA each require explicit runtime flags.

## Local checks

```powershell
npm ci
npm run check
python -m pip install -r services/dialer/requirements.txt -r services/whatsapp-rpa/requirements.txt
python -m pytest services/dialer/tests services/whatsapp-rpa/tests
```

## Local stack

```powershell
copy .env.example .env
docker compose -f infra/docker-compose.yml up --build
```

The default stack starts Postgres, Redis, the dashboard, the dialer, the RPA adapter, and Caddy. Provider egress remains blocked until runtime flags and credentials are configured outside git.
