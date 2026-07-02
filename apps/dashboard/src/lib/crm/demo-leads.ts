import type { LeadRow } from "@/utils/supabase/types";

const now = new Date();

function minutesAgo(minutes: number): string {
  return new Date(now.getTime() - minutes * 60_000).toISOString();
}

export const bandejaLeads: LeadRow[] = [
  {
    id: 101,
    name: "Camila Rios",
    phone: "+573001234567",
    flow: "A",
    status: "caliente",
    cupo_preaprobado: 8400000,
    universidad: "Universidad Santo Tomas",
    unread_count: 2,
    last_message_preview: "Si, en un rato envio el recibo. Un asesor me acompana?",
    last_message_at: minutesAgo(8),
    assigned_advisor_id: null,
    created_at: minutesAgo(120),
    updated_at: minutesAgo(8),
  },
  {
    id: 102,
    name: "Andres Mejia",
    phone: "+573009876543",
    flow: "B",
    status: "respondio",
    cupo_preaprobado: 11200000,
    universidad: "UDES",
    unread_count: 1,
    last_message_preview: "Me interesa retomar, quiero que me confirmen condiciones.",
    last_message_at: minutesAgo(18),
    assigned_advisor_id: null,
    created_at: minutesAgo(180),
    updated_at: minutesAgo(18),
  },
  {
    id: 103,
    name: "Laura Gomez",
    phone: "+573105551214",
    flow: "A",
    status: "interesado",
    cupo_preaprobado: 6900000,
    universidad: "UNAB",
    unread_count: 0,
    last_message_preview: "Necesito confirmar la fecha limite de pago.",
    last_message_at: minutesAgo(35),
    assigned_advisor_id: null,
    created_at: minutesAgo(260),
    updated_at: minutesAgo(35),
  },
  {
    id: 104,
    name: "Santiago Duarte",
    phone: "+573116668899",
    flow: "B",
    status: "whatsapp_enviado",
    cupo_preaprobado: 5200000,
    universidad: "UIS",
    unread_count: 0,
    last_message_preview: "Mensaje de continuidad enviado por WhatsApp.",
    last_message_at: minutesAgo(52),
    assigned_advisor_id: null,
    created_at: minutesAgo(320),
    updated_at: minutesAgo(52),
  },
];

export const misClientesLeads: LeadRow[] = [
  {
    id: 201,
    name: "Valentina Herrera",
    phone: "+573204441122",
    flow: "A",
    status: "en_gestion",
    cupo_preaprobado: 9800000,
    universidad: "Universidad de Santander",
    unread_count: 1,
    last_message_preview: "Ya tengo el recibo de matricula listo para enviar.",
    last_message_at: minutesAgo(14),
    assigned_advisor_id: "asesor-demo",
    created_at: minutesAgo(420),
    updated_at: minutesAgo(14),
  },
  {
    id: 202,
    name: "Mateo Castillo",
    phone: "+573187778899",
    flow: "B",
    status: "en_gestion",
    cupo_preaprobado: 7600000,
    universidad: "UPB",
    unread_count: 0,
    last_message_preview: "Prefiero que me llamen despues de las 3 p.m.",
    last_message_at: minutesAgo(70),
    assigned_advisor_id: "asesor-demo",
    created_at: minutesAgo(500),
    updated_at: minutesAgo(70),
  },
  {
    id: 203,
    name: "Isabella Vargas",
    phone: "+573155556677",
    flow: "A",
    status: "ganado",
    cupo_preaprobado: 12500000,
    universidad: "Universidad Autonoma de Bucaramanga",
    unread_count: 0,
    last_message_preview: "Documentos completos. Pendiente desembolso.",
    last_message_at: minutesAgo(240),
    assigned_advisor_id: "asesor-demo",
    created_at: minutesAgo(780),
    updated_at: minutesAgo(240),
  },
];

export function findDemoLead(id: number): LeadRow | undefined {
  return [...bandejaLeads, ...misClientesLeads].find((lead) => lead.id === id);
}
