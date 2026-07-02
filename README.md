# CoopFuturo

Scalable public monorepo for the CoopFuturo PULSO pilot: CRM dashboard, dialer orchestration, ElevenLabs post-call webhooks, WhatsApp handoff adapters, contracts, and VPS deployment assets.

## Repository layout

```text
apps/dashboard          Next.js CRM dashboard and public/internal API routes
services/dialer         FastAPI dialer service for preflight and safe call dispatch
services/whatsapp-rpa   Isolated WhatsApp Web RPA adapter, disabled by default
packages/contracts      Shared TypeScript contracts and validation schemas
infra                   Docker Compose, Caddy, database bootstrap, env examples
docs                    Architecture, security, and pilot runbooks
scripts                 Repo hygiene tooling
```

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
