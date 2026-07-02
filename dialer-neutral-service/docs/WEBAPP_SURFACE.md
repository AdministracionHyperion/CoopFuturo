# WebApp Surface

Framework detectado: Next.js / TypeScript.

Ruta relevante observada:

- `WebApp/app/api/demo-call/route.ts`

Comportamiento:

- Actua como proxy server-side hacia `POST /api/demo/call` del Dialer.
- Lee `DEMO_API_KEY` del entorno server-side; no debe exponerse al browser.
- Usa `DIALER_API_INTERNAL_URL` o `NEXT_PUBLIC_API_URL` como base URL.
- Valida presencia de `phone` y `consent=true` antes de reenviar.
- Reenvia `dynamic_vars` si vienen en el request.

No se copio build, `.next`, `node_modules`, logs ni datos reales del WebApp.
