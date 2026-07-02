export type LeadRow = {
  id: number;
  name: string;
  phone: string;
  flow: "A" | "B";
  status:
    | "nuevo"
    | "llamado"
    | "interesado"
    | "whatsapp_enviado"
    | "respondio"
    | "caliente"
    | "en_gestion"
    | "ganado"
    | "perdido";
  cupo_preaprobado: number | null;
  universidad: string | null;
  unread_count: number;
  last_message_preview: string | null;
  last_message_at: string | null;
  assigned_advisor_id: string | null;
  created_at: string;
  updated_at: string;
};
