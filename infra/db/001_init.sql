create table if not exists roles (
  id bigserial primary key,
  name text not null unique,
  created_at timestamptz not null default now()
);

create table if not exists users (
  id bigserial primary key,
  email text not null unique,
  display_name text not null,
  role_id bigint references roles(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists campaigns (
  id bigserial primary key,
  campaign_id text not null unique,
  name text not null,
  flujo text check (flujo in ('A', 'B')),
  status text not null default 'draft',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists leads (
  id bigserial primary key,
  campaign_id bigint not null references campaigns(id) on delete cascade,
  lead_id text not null unique,
  phone text not null,
  first_name text not null,
  flujo text not null check (flujo in ('A', 'B')),
  cupo text,
  universidad text,
  consent boolean not null default true,
  status text not null default 'pending',
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists ddi_pool (
  id bigserial primary key,
  provider text not null,
  phone_ref text not null,
  agent_ref text,
  flujo text check (flujo in ('A', 'B')),
  enabled boolean not null default false,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists call_attempts (
  id bigserial primary key,
  lead_id text not null,
  conversation_id text not null unique,
  flujo text not null check (flujo in ('A', 'B')),
  outcome text not null,
  quiere_continuar boolean not null default false,
  created_at timestamptz not null default now()
);

create table if not exists provider_events (
  id bigserial primary key,
  provider text not null,
  event_type text not null,
  external_id text,
  payload jsonb not null default '{}'::jsonb,
  received_at timestamptz not null default now(),
  unique (provider, external_id, event_type)
);

create table if not exists whatsapp_handoffs (
  id bigserial primary key,
  lead_id text not null,
  phone text not null,
  first_name text not null,
  flujo text not null check (flujo in ('A', 'B')),
  conversation_id text not null unique,
  adapter_mode text not null default 'webhook',
  status text not null default 'pending',
  payload jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists messages (
  id bigserial primary key,
  lead_id text,
  phone text not null,
  direction text not null check (direction in ('inbound', 'outbound')),
  channel text not null default 'whatsapp',
  status text not null,
  text text not null,
  created_at timestamptz not null default now()
);

create table if not exists opt_outs (
  id bigserial primary key,
  phone text not null unique,
  reason text not null,
  source text not null,
  created_at timestamptz not null default now()
);

create table if not exists outbox_jobs (
  id bigserial primary key,
  job_type text not null,
  status text not null default 'pending',
  dedupe_key text unique,
  payload jsonb not null default '{}'::jsonb,
  attempts int not null default 0,
  available_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists audit_logs (
  id bigserial primary key,
  actor text not null default 'system',
  action text not null,
  entity_type text not null,
  entity_id text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists leads_campaign_status_idx on leads(campaign_id, status);
create index if not exists leads_phone_idx on leads(phone);
create index if not exists provider_events_received_idx on provider_events(received_at desc);
create index if not exists outbox_jobs_status_available_idx on outbox_jobs(status, available_at);
