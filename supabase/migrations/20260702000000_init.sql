-- CoopFuturo PULSO — esquema inicial para Supabase (PostgreSQL)
-- Ejecutar en: Supabase Dashboard → SQL Editor → New query → Run
-- Requiere: proyecto con Auth habilitado (Email/Password)

-- ---------------------------------------------------------------------------
-- Extensiones
-- ---------------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ---------------------------------------------------------------------------
-- Tipos enumerados
-- ---------------------------------------------------------------------------
CREATE TYPE public.user_role AS ENUM ('advisor', 'admin');

CREATE TYPE public.campaign_flow AS ENUM ('A', 'B');

CREATE TYPE public.campaign_status AS ENUM ('draft', 'running', 'completed', 'paused');

CREATE TYPE public.template_status AS ENUM ('approved', 'pending', 'rejected');

-- Embudo PULSO / contrato 7.3 (compartido con orquestador y dashboard)
CREATE TYPE public.lead_status AS ENUM (
  'nuevo',
  'llamado',
  'interesado',
  'whatsapp_enviado',
  'respondio',
  'caliente',
  'en_gestion',
  'ganado',
  'perdido'
);

CREATE TYPE public.lead_result AS ENUM ('ganado', 'perdido');

CREATE TYPE public.message_direction AS ENUM ('inbound', 'outbound');

CREATE TYPE public.message_delivery_status AS ENUM (
  'pending',
  'sent',
  'delivered',
  'read',
  'received',
  'failed',
  'blocked'
);

CREATE TYPE public.lead_event_type AS ENUM (
  'lead_created',
  'call_started',
  'call_completed',
  'intention_positive',
  'whatsapp_sent',
  'whatsapp_received',
  'attachment_received',
  'handoff_requested',
  'lead_taken',
  'status_changed',
  'note_added',
  'closed_won',
  'closed_lost',
  'system'
);

CREATE TYPE public.attachment_kind AS ENUM ('receipt', 'document', 'image', 'other');

-- ---------------------------------------------------------------------------
-- Perfiles (1:1 con auth.users — login Supabase)
-- ---------------------------------------------------------------------------
CREATE TABLE public.profiles (
  id UUID PRIMARY KEY REFERENCES auth.users (id) ON DELETE CASCADE,
  email TEXT NOT NULL,
  full_name TEXT NOT NULL DEFAULT '',
  role public.user_role NOT NULL DEFAULT 'advisor',
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  avatar_url TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX profiles_role_idx ON public.profiles (role);
CREATE INDEX profiles_email_idx ON public.profiles (email);

-- ---------------------------------------------------------------------------
-- Plantillas WhatsApp (Meta)
-- ---------------------------------------------------------------------------
CREATE TABLE public.templates (
  id BIGSERIAL PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  content TEXT NOT NULL,
  language TEXT NOT NULL DEFAULT 'es',
  status public.template_status NOT NULL DEFAULT 'pending',
  meta_template_id TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- Campañas (batch llamadas + plantilla de apertura)
-- ---------------------------------------------------------------------------
CREATE TABLE public.campaigns (
  id BIGSERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  flow public.campaign_flow NOT NULL DEFAULT 'A',
  template_id BIGINT REFERENCES public.templates (id) ON DELETE SET NULL,
  agent_id TEXT,
  phone_number_id TEXT,
  status public.campaign_status NOT NULL DEFAULT 'draft',
  created_by UUID REFERENCES public.profiles (id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX campaigns_status_idx ON public.campaigns (status);
CREATE INDEX campaigns_flow_idx ON public.campaigns (flow);

-- ---------------------------------------------------------------------------
-- Leads (contactos / asociados)
-- ---------------------------------------------------------------------------
CREATE TABLE public.leads (
  id BIGSERIAL PRIMARY KEY,
  campaign_id BIGINT REFERENCES public.campaigns (id) ON DELETE SET NULL,
  external_id TEXT,
  name TEXT NOT NULL,
  phone TEXT NOT NULL,
  phone_normalized TEXT GENERATED ALWAYS AS (regexp_replace(phone, '[^0-9+]', '', 'g')) STORED,
  flow public.campaign_flow NOT NULL DEFAULT 'A',
  status public.lead_status NOT NULL DEFAULT 'nuevo',
  cupo_preaprobado NUMERIC(14, 2),
  universidad TEXT,
  programa TEXT,
  quiere_continuar BOOLEAN,
  elevenlabs_conversation_id TEXT,
  assigned_advisor_id UUID REFERENCES public.profiles (id) ON DELETE SET NULL,
  taken_at TIMESTAMPTZ,
  closed_at TIMESTAMPTZ,
  close_result public.lead_result,
  close_reason TEXT,
  last_message_preview TEXT,
  last_message_at TIMESTAMPTZ,
  unread_count INT NOT NULL DEFAULT 0,
  metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT leads_phone_campaign_unique UNIQUE (campaign_id, phone_normalized)
);

CREATE INDEX leads_status_idx ON public.leads (status);
CREATE INDEX leads_flow_idx ON public.leads (flow);
CREATE INDEX leads_assigned_advisor_idx ON public.leads (assigned_advisor_id);
CREATE INDEX leads_phone_idx ON public.leads (phone_normalized);
CREATE INDEX leads_hot_queue_idx ON public.leads (status, taken_at)
  WHERE status IN ('caliente', 'respondio', 'en_gestion') AND assigned_advisor_id IS NULL;

-- ---------------------------------------------------------------------------
-- Notas internas (asesor)
-- ---------------------------------------------------------------------------
CREATE TABLE public.lead_notes (
  id BIGSERIAL PRIMARY KEY,
  lead_id BIGINT NOT NULL REFERENCES public.leads (id) ON DELETE CASCADE,
  author_id UUID NOT NULL REFERENCES public.profiles (id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX lead_notes_lead_idx ON public.lead_notes (lead_id, created_at DESC);

-- ---------------------------------------------------------------------------
-- Adjuntos (recibo de matrícula, etc.)
-- ---------------------------------------------------------------------------
CREATE TABLE public.lead_attachments (
  id BIGSERIAL PRIMARY KEY,
  lead_id BIGINT NOT NULL REFERENCES public.leads (id) ON DELETE CASCADE,
  kind public.attachment_kind NOT NULL DEFAULT 'receipt',
  storage_path TEXT NOT NULL,
  file_name TEXT,
  mime_type TEXT,
  size_bytes BIGINT,
  uploaded_by UUID REFERENCES public.profiles (id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX lead_attachments_lead_idx ON public.lead_attachments (lead_id);

-- ---------------------------------------------------------------------------
-- Mensajes WhatsApp (CRM + canal Andrés)
-- ---------------------------------------------------------------------------
CREATE TABLE public.messages (
  id BIGSERIAL PRIMARY KEY,
  lead_id BIGINT REFERENCES public.leads (id) ON DELETE CASCADE,
  phone TEXT NOT NULL,
  direction public.message_direction NOT NULL,
  body TEXT NOT NULL,
  media_url TEXT,
  provider_message_id TEXT,
  status public.message_delivery_status NOT NULL DEFAULT 'pending',
  sent_by UUID REFERENCES public.profiles (id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX messages_lead_idx ON public.messages (lead_id, created_at);
CREATE INDEX messages_phone_idx ON public.messages (phone, created_at DESC);

-- ---------------------------------------------------------------------------
-- Auditoría / embudo (alimenta dashboard Sebas)
-- ---------------------------------------------------------------------------
CREATE TABLE public.lead_events (
  id BIGSERIAL PRIMARY KEY,
  lead_id BIGINT NOT NULL REFERENCES public.leads (id) ON DELETE CASCADE,
  event_type public.lead_event_type NOT NULL,
  from_status public.lead_status,
  to_status public.lead_status,
  actor_id UUID REFERENCES public.profiles (id) ON DELETE SET NULL,
  payload JSONB NOT NULL DEFAULT '{}'::JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX lead_events_lead_idx ON public.lead_events (lead_id, created_at DESC);
CREATE INDEX lead_events_type_idx ON public.lead_events (event_type, created_at DESC);

-- ---------------------------------------------------------------------------
-- Config WhatsApp (servidor; RLS muy restrictiva)
-- ---------------------------------------------------------------------------
CREATE TABLE public.whatsapp_config (
  id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  access_token TEXT NOT NULL,
  phone_number_id TEXT NOT NULL,
  business_account_id TEXT NOT NULL,
  verify_token TEXT NOT NULL,
  display_phone_number TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- Idempotencia webhooks (llamada → WhatsApp)
-- ---------------------------------------------------------------------------
CREATE TABLE public.webhook_idempotency (
  id BIGSERIAL PRIMARY KEY,
  source TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  payload_hash TEXT,
  response JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (source, idempotency_key)
);

-- ---------------------------------------------------------------------------
-- updated_at automático
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$;

CREATE TRIGGER profiles_updated_at
  BEFORE UPDATE ON public.profiles
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER templates_updated_at
  BEFORE UPDATE ON public.templates
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER campaigns_updated_at
  BEFORE UPDATE ON public.campaigns
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER leads_updated_at
  BEFORE UPDATE ON public.leads
  FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Perfil al registrarse en Auth
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  INSERT INTO public.profiles (id, email, full_name, role)
  VALUES (
    NEW.id,
    COALESCE(NEW.email, ''),
    COALESCE(NEW.raw_user_meta_data ->> 'full_name', split_part(COALESCE(NEW.email, 'usuario'), '@', 1)),
    COALESCE((NEW.raw_user_meta_data ->> 'role')::public.user_role, 'advisor')
  );
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- Helper: registrar cambio de estado + evento
CREATE OR REPLACE FUNCTION public.transition_lead_status(
  p_lead_id BIGINT,
  p_to_status public.lead_status,
  p_event_type public.lead_event_type,
  p_actor_id UUID DEFAULT NULL,
  p_payload JSONB DEFAULT '{}'::JSONB
)
RETURNS public.leads
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_lead public.leads;
  v_from public.lead_status;
BEGIN
  SELECT * INTO v_lead FROM public.leads WHERE id = p_lead_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'lead_not_found';
  END IF;

  v_from := v_lead.status;

  UPDATE public.leads
  SET status = p_to_status
  WHERE id = p_lead_id
  RETURNING * INTO v_lead;

  INSERT INTO public.lead_events (lead_id, event_type, from_status, to_status, actor_id, payload)
  VALUES (p_lead_id, p_event_type, v_from, p_to_status, p_actor_id, p_payload);

  RETURN v_lead;
END;
$$;

-- ---------------------------------------------------------------------------
-- Row Level Security (RLS)
-- ---------------------------------------------------------------------------
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leads ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lead_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lead_attachments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lead_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.campaigns ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.templates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.whatsapp_config ENABLE ROW LEVEL SECURITY;

CREATE OR REPLACE FUNCTION public.current_user_role()
RETURNS public.user_role
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT role FROM public.profiles WHERE id = auth.uid();
$$;

-- Perfiles: ver/editar el propio; admin ve todos
CREATE POLICY profiles_select_own ON public.profiles
  FOR SELECT TO authenticated
  USING (id = auth.uid() OR public.current_user_role() = 'admin');

CREATE POLICY profiles_update_own ON public.profiles
  FOR UPDATE TO authenticated
  USING (id = auth.uid() OR public.current_user_role() = 'admin')
  WITH CHECK (id = auth.uid() OR public.current_user_role() = 'admin');

-- Leads: admin todo; asesor sin asignar (caliente/respondio) o asignados a él
CREATE POLICY leads_select ON public.leads
  FOR SELECT TO authenticated
  USING (
    public.current_user_role() = 'admin'
    OR assigned_advisor_id = auth.uid()
    OR (
      assigned_advisor_id IS NULL
      AND status IN ('caliente', 'respondio', 'en_gestion', 'interesado')
    )
  );

CREATE POLICY leads_update ON public.leads
  FOR UPDATE TO authenticated
  USING (
    public.current_user_role() = 'admin'
    OR assigned_advisor_id = auth.uid()
    OR (
      assigned_advisor_id IS NULL
      AND status IN ('caliente', 'respondio', 'interesado')
    )
  )
  WITH CHECK (
    public.current_user_role() = 'admin'
    OR assigned_advisor_id = auth.uid()
  );

-- Mensajes: mismos leads visibles
CREATE POLICY messages_select ON public.messages
  FOR SELECT TO authenticated
  USING (
    public.current_user_role() = 'admin'
    OR EXISTS (
      SELECT 1 FROM public.leads l
      WHERE l.id = messages.lead_id
        AND (
          l.assigned_advisor_id = auth.uid()
          OR (
            l.assigned_advisor_id IS NULL
            AND l.status IN ('caliente', 'respondio', 'en_gestion', 'interesado')
          )
        )
    )
  );

CREATE POLICY messages_insert ON public.messages
  FOR INSERT TO authenticated
  WITH CHECK (
    public.current_user_role() IN ('admin', 'advisor')
  );

-- Notas y adjuntos ligados al lead visible
CREATE POLICY lead_notes_all ON public.lead_notes
  FOR ALL TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.leads l
      WHERE l.id = lead_notes.lead_id
        AND (l.assigned_advisor_id = auth.uid() OR public.current_user_role() = 'admin')
    )
  );

CREATE POLICY lead_attachments_select ON public.lead_attachments
  FOR SELECT TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.leads l
      WHERE l.id = lead_attachments.lead_id
        AND (l.assigned_advisor_id = auth.uid() OR public.current_user_role() = 'admin')
    )
  );

CREATE POLICY lead_events_select ON public.lead_events
  FOR SELECT TO authenticated
  USING (
    public.current_user_role() = 'admin'
    OR EXISTS (
      SELECT 1 FROM public.leads l
      WHERE l.id = lead_events.lead_id AND l.assigned_advisor_id = auth.uid()
    )
  );

-- Campañas y plantillas: lectura asesor; escritura admin (ajustar según operación)
CREATE POLICY campaigns_select ON public.campaigns
  FOR SELECT TO authenticated USING (TRUE);

CREATE POLICY templates_select ON public.templates
  FOR SELECT TO authenticated USING (TRUE);

CREATE POLICY whatsapp_config_deny_all ON public.whatsapp_config
  FOR ALL TO authenticated USING (FALSE);

-- ---------------------------------------------------------------------------
-- Realtime (opcional): habilitar en Dashboard → Database → Replication
-- para: public.messages, public.leads, public.lead_events
-- ---------------------------------------------------------------------------

-- ---------------------------------------------------------------------------
-- Storage (ejecutar aparte si usas recibos en bucket)
-- Bucket sugerido: lead-attachments (privado)
-- ---------------------------------------------------------------------------
-- insert into storage.buckets (id, name, public) values ('lead-attachments', 'lead-attachments', false);
