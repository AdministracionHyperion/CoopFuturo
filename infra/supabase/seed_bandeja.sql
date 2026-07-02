-- Datos de demo para la bandeja CRM (ejecutar en SQL Editor de Supabase)
-- No requiere campaña previa (campaign_id queda NULL).

INSERT INTO public.leads (
  name,
  phone,
  flow,
  status,
  cupo_preaprobado,
  universidad,
  last_message_preview,
  unread_count
)
VALUES
  (
    'Camila Ríos',
    '+573001234567',
    'A',
    'caliente',
    15000000,
    'Universidad Santo Tomás',
    'Hola, ya envié el recibo de matrícula',
    1
  ),
  (
    'Andrés Mejía',
    '+573009876543',
    'B',
    'respondio',
    8000000,
    'UDES',
    'Me interesa retomar el crédito',
    0
  ),
  (
    'Laura Gómez',
    '+573001112233',
    'A',
    'en_gestion',
    12000000,
    'Universidad Libre',
    '¿Cuál es la cuota mensual?',
    2
  );
