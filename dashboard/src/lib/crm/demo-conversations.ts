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
};

export function getDemoThread(lead: LeadRow): DemoMessage[] {
  const byPhone = demoConversationsByPhone[lead.phone];
  if (byPhone?.length) {
    return byPhone;
  }

  if (lead.status === 'caliente' || lead.status === 'respondio') {
    return [
      {
        id: 'fallback-o',
        direction: 'outbound',
        text: `Hola ${lead.name.split(' ')[0]}, te contactamos de CoopFuturo por tu proceso de crédito educativo.`,
        time: '09:00',
      },
      {
        id: 'fallback-i',
        direction: 'inbound',
        text: lead.last_message_preview || 'Hola, sí estoy interesado/a en continuar.',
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
