# CoopFuturo — PULSO

Plataforma de conversión conversacional para CoopFuturo (llamadas IA, WhatsApp, CRM de asesores y dashboard).

## Desarrollo local (login / dashboard Next.js)

```bash
cd dashboard
npm install
npm run dev
```

Abrir [http://localhost:3000](http://localhost:3000) — pantalla de login (base visual del producto).

Rutas legacy del prototipo anterior: `/metrics`, `/chat`, `/campaigns`, `/templates`, `/settings`.

## Estructura

- `dashboard/` — Frontend Next.js (login, CRM y panel en construcción)
- `dialer-neutral-service/` — Servicio de marcación / integración ElevenLabs
- `PULSO_Coopfuturo.docx` — Especificación interna del piloto

## Seguridad

No subir `.env` ni tokens. Copiar `dashboard/.env.example` a `.env` en local.
