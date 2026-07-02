-- Datos de demo para piloto (opcional). Ejecutar DESPUÉS de schema.sql
-- y de crear al menos un usuario en Supabase Auth.

-- Reemplaza con el UUID de un usuario asesor existente en auth.users:
-- SELECT id, email FROM auth.users;

-- INSERT INTO public.templates (name, content, language, status)
-- VALUES (
--   'info_credito_preaprobado',
--   'Hola {{1}}, te contactamos de CoopFuturo. Según lo acordado, envíanos tu recibo de matrícula.',
--   'es',
--   'approved'
-- );

-- INSERT INTO public.campaigns (name, flow, template_id, status)
-- VALUES ('Continuación demo', 'A', 1, 'running');

-- INSERT INTO public.leads (campaign_id, name, phone, flow, status, cupo_preaprobado, universidad)
-- VALUES
--   (1, 'Camila Ríos', '+573001234567', 'A', 'caliente', 15000000, 'Universidad Santo Tomás'),
--   (1, 'Andrés Mejía', '+573009876543', 'B', 'respondio', 8000000, 'UDES');
