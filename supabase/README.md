# Supabase — CoopFuturo

## Orden de ejecución

1. Crear proyecto en [Supabase](https://supabase.com).
2. **Authentication → Providers → Email** activado.
3. **SQL Editor** → pegar y ejecutar `schema.sql` completo.
4. Crear usuarios de prueba (Auth → Users → Add user).
5. (Opcional) `seed_demo.sql` con IDs reales.
6. **Database → Replication** → activar `leads`, `messages`, `lead_events` para Realtime.

## Variables para el dashboard (`.env`)

```env
NEXT_PUBLIC_SUPABASE_URL=https://xxxx.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_ROLE_KEY=eyJ...   # solo servidor, nunca en el cliente
DATABASE_URL=postgresql://postgres.[ref]:[password]@aws-0-....pooler.supabase.com:6543/postgres
```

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
