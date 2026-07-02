-- Seed de desarrollo local (supabase start / db reset lo ejecuta automáticamente).
-- Genera asesores, campañas y ~9.800 leads con su historial completo en lead_events,
-- para que el embudo y el ranking de asesores se calculen sobre datos reales.

-- ---------------------------------------------------------------------------
-- Asesores (auth.users -> trigger crea profiles automáticamente)
-- ---------------------------------------------------------------------------
do $$
declare
  advisor_ids uuid[] := array[
    '11111111-1111-1111-1111-111111111101'::uuid,
    '11111111-1111-1111-1111-111111111102'::uuid,
    '11111111-1111-1111-1111-111111111103'::uuid,
    '11111111-1111-1111-1111-111111111104'::uuid,
    '11111111-1111-1111-1111-111111111105'::uuid,
    '11111111-1111-1111-1111-111111111106'::uuid
  ];
  advisor_names text[] := array[
    'Camila Ríos', 'Andrés Mejía', 'Laura Gómez', 'Diego Torres', 'Valentina Cruz', 'Santiago Ruiz'
  ];
  admin_id uuid := '22222222-2222-2222-2222-222222222201'::uuid;
  i int;
begin
  insert into auth.users (
    id, instance_id, aud, role, email, encrypted_password, email_confirmed_at,
    created_at, updated_at, raw_app_meta_data, raw_user_meta_data
  ) values (
    admin_id, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
    'admin@coopfuturo.com', crypt('demo12345', gen_salt('bf')), now(), now(), now(),
    '{"provider":"email","providers":["email"]}'::jsonb,
    jsonb_build_object('full_name', 'Admin CoopFuturo', 'role', 'admin')
  );

  for i in 1..6 loop
    insert into auth.users (
      id, instance_id, aud, role, email, encrypted_password, email_confirmed_at,
      created_at, updated_at, raw_app_meta_data, raw_user_meta_data
    ) values (
      advisor_ids[i], '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
      lower(regexp_replace(advisor_names[i], '[^a-zA-Z]', '', 'g')) || '@coopfuturo.com',
      crypt('demo12345', gen_salt('bf')), now(), now(), now(),
      '{"provider":"email","providers":["email"]}'::jsonb,
      jsonb_build_object('full_name', advisor_names[i], 'role', 'advisor')
    );
  end loop;
end $$;

-- ---------------------------------------------------------------------------
-- Plantillas y campañas
-- ---------------------------------------------------------------------------
insert into public.templates (name, content, language, status) values
  ('info_credito_preaprobado', 'Hola {{1}}, te contactamos de CoopFuturo. Según lo acordado, envíanos tu recibo de matrícula.', 'es', 'approved'),
  ('recordatorio_reactivacion', 'Hola {{1}}, tienes un cupo preaprobado esperándote en CoopFuturo.', 'es', 'approved');

insert into public.campaigns (name, flow, template_id, agent_id, phone_number_id, status, created_by) values
  ('Continuación 2026-1 · Flujo A', 'A', 1, 'demo-agent-a', 'demo-phone-a', 'running', '22222222-2222-2222-2222-222222222201'),
  ('Reactivación 2026-1 · Flujo B', 'B', 2, 'demo-agent-b', 'demo-phone-b', 'running', '22222222-2222-2222-2222-222222222201');

-- ---------------------------------------------------------------------------
-- Leads + historial de eventos por flujo
-- ---------------------------------------------------------------------------
do $$
declare
  advisor_ids uuid[] := array[
    '11111111-1111-1111-1111-111111111101'::uuid,
    '11111111-1111-1111-1111-111111111102'::uuid,
    '11111111-1111-1111-1111-111111111103'::uuid,
    '11111111-1111-1111-1111-111111111104'::uuid,
    '11111111-1111-1111-1111-111111111105'::uuid,
    '11111111-1111-1111-1111-111111111106'::uuid
  ];
  universidades text[] := array['Universidad Santo Tomás', 'UDES', 'UNAB', 'Uniminuto', 'UPB', 'Universidad del Norte'];

  flow_a_stages public.lead_status[] := array['nuevo','llamado','interesado','whatsapp_enviado','respondio','caliente','en_gestion']::public.lead_status[];
  flow_a_events public.lead_event_type[] := array['lead_created','call_completed','intention_positive','whatsapp_sent','whatsapp_received','handoff_requested','lead_taken']::public.lead_event_type[];
  flow_a_thresholds int[] := array[5000,4180,2640,2310,1450,980,640];
  flow_a_won int := 410;

  flow_b_stages public.lead_status[] := array['nuevo','whatsapp_enviado','respondio','caliente','en_gestion']::public.lead_status[];
  flow_b_events public.lead_event_type[] := array['lead_created','whatsapp_sent','whatsapp_received','handoff_requested','lead_taken']::public.lead_event_type[];
  flow_b_thresholds int[] := array[4800,4500,2100,1400,900];
  flow_b_won int := 520;

  lead_id bigint;
  advisor uuid;
  max_k int;
  j int;
  base_ts timestamptz;
  ev_ts timestamptz;
  won_seen int;
  resolved_status public.lead_result;
  i int;
begin
  -- Flujo A: campaign_id = 1
  won_seen := 0;
  for i in 1..5000 loop
    max_k := 0;
    for j in 1..array_length(flow_a_thresholds, 1) loop
      if i <= flow_a_thresholds[j] then
        max_k := j;
      end if;
    end loop;

    base_ts := now() - (random() * interval '21 days');
    advisor := null;
    resolved_status := null;

    insert into public.leads (campaign_id, name, phone, flow, status, universidad, cupo_preaprobado, created_at, updated_at)
    values (
      1, 'Lead A-' || i, '+5730' || lpad(i::text, 7, '0'), 'A',
      flow_a_stages[max_k],
      universidades[1 + (i % array_length(universidades,1))],
      (5000000 + (i % 20) * 750000)::numeric,
      base_ts, base_ts
    )
    returning id into lead_id;

    ev_ts := base_ts;
    for j in 1..max_k loop
      ev_ts := ev_ts + interval '4 hours';
      insert into public.lead_events (lead_id, event_type, from_status, to_status, created_at)
      values (
        lead_id, flow_a_events[j],
        case when j = 1 then null else flow_a_stages[j-1] end,
        flow_a_stages[j],
        ev_ts
      );
    end loop;

    if max_k = array_length(flow_a_stages, 1) then
      advisor := advisor_ids[1 + (i % 6)];
      won_seen := won_seen + 1;
      resolved_status := case when won_seen <= flow_a_won then 'ganado' else 'perdido' end;
      ev_ts := ev_ts + interval '1 day';

      update public.leads
      set assigned_advisor_id = advisor,
          taken_at = ev_ts - interval '20 hours',
          closed_at = ev_ts,
          close_result = resolved_status,
          close_reason = case when resolved_status = 'perdido' then 'No responde tras seguimiento' else null end,
          status = resolved_status::text::public.lead_status
      where id = lead_id;

      insert into public.lead_events (lead_id, event_type, from_status, to_status, actor_id, created_at)
      values (
        lead_id, (case when resolved_status = 'ganado' then 'closed_won' else 'closed_lost' end)::public.lead_event_type,
        'en_gestion', resolved_status::text::public.lead_status, advisor, ev_ts
      );
    end if;
  end loop;

  -- Flujo B: campaign_id = 2
  won_seen := 0;
  for i in 1..4800 loop
    max_k := 0;
    for j in 1..array_length(flow_b_thresholds, 1) loop
      if i <= flow_b_thresholds[j] then
        max_k := j;
      end if;
    end loop;

    base_ts := now() - (random() * interval '21 days');
    advisor := null;
    resolved_status := null;

    insert into public.leads (campaign_id, name, phone, flow, status, universidad, cupo_preaprobado, created_at, updated_at)
    values (
      2, 'Lead B-' || i, '+5731' || lpad(i::text, 7, '0'), 'B',
      flow_b_stages[max_k],
      universidades[1 + (i % array_length(universidades,1))],
      (4000000 + (i % 20) * 600000)::numeric,
      base_ts, base_ts
    )
    returning id into lead_id;

    ev_ts := base_ts;
    for j in 1..max_k loop
      ev_ts := ev_ts + interval '3 hours';
      insert into public.lead_events (lead_id, event_type, from_status, to_status, created_at)
      values (
        lead_id, flow_b_events[j],
        case when j = 1 then null else flow_b_stages[j-1] end,
        flow_b_stages[j],
        ev_ts
      );
    end loop;

    -- Excepciones: una minoria de leads B tambien recibió llamada (120) o quedó interesado (80)
    if i <= 120 then
      insert into public.lead_events (lead_id, event_type, from_status, to_status, created_at)
      values (lead_id, 'call_completed', 'nuevo', 'llamado', base_ts + interval '2 hours');
    end if;
    if i <= 80 then
      insert into public.lead_events (lead_id, event_type, from_status, to_status, created_at)
      values (lead_id, 'intention_positive', 'llamado', 'interesado', base_ts + interval '3 hours');
    end if;

    if max_k = array_length(flow_b_stages, 1) then
      advisor := advisor_ids[1 + (i % 6)];
      won_seen := won_seen + 1;
      resolved_status := case when won_seen <= flow_b_won then 'ganado' else 'perdido' end;
      ev_ts := ev_ts + interval '1 day';

      update public.leads
      set assigned_advisor_id = advisor,
          taken_at = ev_ts - interval '14 hours',
          closed_at = ev_ts,
          close_result = resolved_status,
          close_reason = case when resolved_status = 'perdido' then 'No responde tras seguimiento' else null end,
          status = resolved_status::text::public.lead_status
      where id = lead_id;

      insert into public.lead_events (lead_id, event_type, from_status, to_status, actor_id, created_at)
      values (
        lead_id, (case when resolved_status = 'ganado' then 'closed_won' else 'closed_lost' end)::public.lead_event_type,
        'en_gestion', resolved_status::text::public.lead_status, advisor, ev_ts
      );
    end if;
  end loop;
end $$;
