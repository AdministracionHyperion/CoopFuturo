-- 12 contactos demo para bandeja CRM (ejecutar en SQL Editor de Supabase)
-- Opcional: DELETE FROM public.leads WHERE phone LIKE '+57300%' AND assigned_advisor_id IS NULL;

INSERT INTO public.leads (
  name,
  phone,
  flow,
  status,
  cupo_preaprobado,
  universidad,
  last_message_preview,
  unread_count,
  last_message_at
)
VALUES
  ('Camila Ríos', '+573001234567', 'A', 'caliente', 15000000, 'Universidad Santo Tomás', 'Hola, ya envié el recibo de matrícula', 1, NOW() - INTERVAL '2 hours'),
  ('Andrés Mejía', '+573009876543', 'B', 'respondio', 8000000, 'UDES', 'Me interesa retomar el crédito', 0, NOW() - INTERVAL '5 hours'),
  ('Santiago Duarte', '+573002223344', 'A', 'caliente', 11000000, 'Universidad Javeriana', '¿Puedo enviar la liquidación mañana?', 2, NOW() - INTERVAL '1 hour'),
  ('Valentina Herrera', '+573003334455', 'B', 'respondio', 9500000, 'Universidad del Norte', 'Sí, quiero continuar el proceso', 1, NOW() - INTERVAL '3 hours'),
  ('Mateo Castillo', '+573004445566', 'A', 'interesado', 7000000, 'EAFIT', 'Vi el cupo en la llamada', 0, NOW() - INTERVAL '1 day'),
  ('Isabella Vargas', '+573005556677', 'A', 'caliente', 13000000, 'Universidad ICESI', 'Estoy lista para subir documentos', 3, NOW() - INTERVAL '30 minutes'),
  ('Nicolás Prieto', '+573006667788', 'B', 'respondio', 6000000, 'UPB Medellín', 'Retomemos por favor', 0, NOW() - INTERVAL '4 hours'),
  ('Mariana Solano', '+573007778899', 'A', 'whatsapp_enviado', 10500000, 'Universidad de los Andes', 'Recibí el mensaje de CoopFuturo', 0, NOW() - INTERVAL '6 hours'),
  ('Felipe Rincón', '+573008889900', 'B', 'caliente', 14000000, 'Universidad EAN', 'Necesito un asesor en el chat', 1, NOW() - INTERVAL '45 minutes'),
  ('Daniela Ortiz', '+573009990011', 'A', 'respondio', 8800000, 'Universidad Minuto de Dios', '¿Cuál es la tasa?', 0, NOW() - INTERVAL '8 hours'),
  ('Juan Pablo Mora', '+573001100223', 'B', 'interesado', 7200000, 'Universidad Piloto', 'Me llamaron ayer', 0, NOW() - INTERVAL '1 day'),
  ('Laura Gómez', '+573001112233', 'A', 'respondio', 12000000, 'Universidad Libre', '¿Cuál es la cuota mensual?', 2, NOW() - INTERVAL '12 hours');
