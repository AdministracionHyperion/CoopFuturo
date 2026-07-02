# Supabase — CoopFuturo

## Orden de ejecución

1. Crear proyecto en [Supabase](https://supabase.com).
2. **Authentication → Providers → Email** activado.
3. **SQL Editor** → ejecutar `schema.sql` completo.
4. **SQL Editor** → (opcional) `seed_bandeja.sql` para ver leads en la bandeja.
5. **Database → Replication** → activar `leads`, `messages`, `lead_events` para Realtime.

## Variables del dashboard (`.env.local`)

```env
NEXT_PUBLIC_SUPABASE_URL=https://xxxx.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
SUPABASE_SERVICE_ROLE_KEY=...   # solo servidor; opcional para script admin
```

## Usuario demo (CRM)

Desde `apps/dashboard/`:

```bash
npm run supabase:create-dev-user
```

Credenciales por defecto:

- **Email:** `asesor.demo@coopfuturo.co`
- **Password:** `CoopFuturoDemo26!`

Si al iniciar sesión dice **Email not confirmed**:

1. Supabase → **Authentication → Users** → usuario → **Confirm user**,  
   **o**
2. **Authentication → Providers → Email** → desactivar **Confirm email** y volver a ejecutar el script.

Con `SUPABASE_SERVICE_ROLE_KEY` en `.env.local`, el script crea el usuario ya confirmado vía Admin API.

## Tablas principales

| Tabla | Uso |
|--------|-----|
| `profiles` | Usuario + rol (`advisor` / `admin`) ligado a `auth.users` |
| `leads` | Contactos, embudo PULSO, asignación al asesor |
| `messages` | WhatsApp inbound/outbound |
| `lead_events` | Auditoría y métricas del dashboard |
| `lead_attachments` | Recibos / documentos |
| `lead_notes` | Notas del asesor |
| `campaigns`, `templates` | Campañas y plantillas |
| `whatsapp_config` | Credenciales Meta (solo backend con service role) |

Login = **Supabase Auth** (`auth.users`); no hay tabla `login` aparte.
