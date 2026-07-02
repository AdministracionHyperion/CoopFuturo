import type { LeadRow } from '@/utils/supabase/types';

export type DemoMessage = {
  id: string;
  direction: 'inbound' | 'outbound';
  text: string;
  time: string;
};

/** Conversaciones simuladas para demo / piloto (hasta conectar canal real). */
export const demoConversationsByPhone: Record<string, DemoMessage[]> = {
  '+573001234567': [
    {
      id: 'm1',
      direction: 'outbound',
      text: 'Hola Camila, te escribe CoopFuturo. Según nuestra llamada, ¿te enviamos la información de tu cupo por aquí?',
      time: '10:02',
    },
    {
      id: 'm2',
      direction: 'inbound',
      text: 'Hola, sí estoy interesada. Vi que tengo cupo preaprobado para este semestre.',
      time: '10:04',
    },
    {
      id: 'm3',
      direction: 'outbound',
      text: 'Excelente. Para continuar solo necesitamos el recibo o liquidación de matrícula de la Universidad Santo Tomás. ¿Lo tienes a la mano?',
      time: '10:05',
    },
    {
      id: 'm4',
      direction: 'inbound',
      text: 'Sí, en un rato se lo envío. ¿Un asesor me acompaña en el proceso?',
      time: '10:07',
    },
  ],
  '+573009876543': [
    {
      id: 'm1',
      direction: 'outbound',
      text: 'Hola Andrés, somos CoopFuturo. Queríamos retomar contigo el tema de tu crédito educativo (Flujo reactivación).',
      time: '09:15',
    },
    {
      id: 'm2',
      direction: 'inbound',
      text: 'Hola, sí me interesa retomar. Estuve viendo opciones en la UDES.',
      time: '09:18',
    },
    {
      id: 'm3',
      direction: 'outbound',
      text: 'Perfecto. Tienes un cupo preaprobado registrado. ¿Te gustaría que un asesor te confirme condiciones por este chat?',
      time: '09:19',
    },
  ],
  '+573005556677': [
    {
      id: 'm1',
      direction: 'outbound',
      text: 'Hola Isabella, te escribe CoopFuturo. Vimos tu cupo preaprobado con la Universidad ICESI. ¿Seguimos por WhatsApp?',
      time: '14:10',
    },
    {
      id: 'm2',
      direction: 'inbound',
      text: 'Hola, sí. Estoy lista para subir documentos.',
      time: '14:12',
    },
    {
      id: 'm3',
      direction: 'outbound',
      text: 'Perfecto. Necesitamos cédula, certificado de matrícula y soporte de ingresos del codeudor. ¿Los tienes en PDF?',
      time: '14:13',
    },
    {
      id: 'm4',
      direction: 'inbound',
      text: 'Sí, los tengo. ¿Se los envío por aquí mismo?',
      time: '14:15',
    },
    {
      id: 'm5',
      direction: 'outbound',
      text: 'Sí, por favor. Un asesor revisará y te confirma el desembolso en las próximas horas.',
      time: '14:16',
    },
  ],
};

export function getDemoThread(lead: LeadRow): DemoMessage[] {
  const phone = lead.phone?.trim();
  const byPhone = phone ? demoConversationsByPhone[phone] : undefined;
  if (byPhone?.length) {
    return byPhone;
  }

  const preview = lead.last_message_preview?.trim();
  const activeStatuses: LeadRow['status'][] = [
    'caliente',
    'respondio',
    'en_gestion',
    'whatsapp_enviado',
    'interesado',
  ];
  const shouldShowThread = activeStatuses.includes(lead.status) || Boolean(preview);

  if (shouldShowThread) {
    const firstName = lead.name.split(' ')[0] || 'cliente';
    return [
      {
        id: 'fallback-o',
        direction: 'outbound',
        text: `Hola ${firstName}, te contactamos de CoopFuturo por tu proceso de crédito educativo.`,
        time: '09:00',
      },
      {
        id: 'fallback-i',
        direction: 'inbound',
        text: preview || 'Hola, sí estoy interesado/a en continuar.',
        time: '09:02',
      },
    ];
  }

  return [
    {
      id: 'empty',
      direction: 'outbound',
      text: 'Aún no hay mensajes en esta conversación.',
      time: '—',
    },
  ];
}

export function flowLabel(flow: LeadRow['flow']): string {
  return flow === 'A' ? 'Continuación' : 'Reactivación';
}
