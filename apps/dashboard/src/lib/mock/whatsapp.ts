import type { FlowValue } from '@/components/dashboard/FlowToggle';

// Datos de demostracion mientras se conecta la API de Meta (ver DASHBOARD_HANDOFF.md fase 3).
const FLOW_A = { enviado: 2310, entregado: 2240, leido: 1790, respondido: 1450, costoPorConversacion: 180 };
const FLOW_B = { enviado: 4500, entregado: 4370, leido: 3200, respondido: 2100, costoPorConversacion: 95 };

const TIER_LIMIT = 10000;
const QUALITY: 'green' | 'yellow' | 'red' = 'green';

export function getWhatsappMock(flow: FlowValue) {
  const raw = flow === 'A' ? FLOW_A : flow === 'B' ? FLOW_B : {
    enviado: FLOW_A.enviado + FLOW_B.enviado,
    entregado: FLOW_A.entregado + FLOW_B.entregado,
    leido: FLOW_A.leido + FLOW_B.leido,
    respondido: FLOW_A.respondido + FLOW_B.respondido,
    costoPorConversacion: Math.round((FLOW_A.costoPorConversacion + FLOW_B.costoPorConversacion) / 2),
  };

  const deliveryRate = raw.enviado > 0 ? (raw.entregado / raw.enviado) * 100 : 0;
  const readRate = raw.entregado > 0 ? (raw.leido / raw.entregado) * 100 : 0;
  const replyRate = raw.leido > 0 ? (raw.respondido / raw.leido) * 100 : 0;

  const stages = [
    { key: 'enviado', label: 'Enviado', count: raw.enviado },
    { key: 'entregado', label: 'Entregado', count: raw.entregado },
    { key: 'leido', label: 'Leído', count: raw.leido },
    { key: 'respondido', label: 'Respondido', count: raw.respondido },
  ];

  return { ...raw, deliveryRate, readRate, replyRate, stages, tierLimit: TIER_LIMIT, quality: QUALITY };
}
