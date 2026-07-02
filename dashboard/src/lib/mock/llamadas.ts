import type { FlowValue } from '@/components/dashboard/FlowToggle';

// Datos de demostracion mientras se conecta el webhook de ElevenLabs (ver DASHBOARD_HANDOFF.md fase 2).
const FLOW_A = {
  intentos: 4180,
  contestada: 2640,
  buzon: 900,
  noContesta: 500,
  invalido: 140,
  duracionSeg: 145,
  intencionPositivaPct: 63,
  costoPorLlamada: 420,
};

const FLOW_B = {
  intentos: 120,
  contestada: 80,
  buzon: 20,
  noContesta: 15,
  invalido: 5,
  duracionSeg: 110,
  intencionPositivaPct: 58,
  costoPorLlamada: 380,
};

export function getLlamadasMock(flow: FlowValue) {
  const raw = flow === 'A' ? FLOW_A : flow === 'B' ? FLOW_B : {
    intentos: FLOW_A.intentos + FLOW_B.intentos,
    contestada: FLOW_A.contestada + FLOW_B.contestada,
    buzon: FLOW_A.buzon + FLOW_B.buzon,
    noContesta: FLOW_A.noContesta + FLOW_B.noContesta,
    invalido: FLOW_A.invalido + FLOW_B.invalido,
    duracionSeg: Math.round((FLOW_A.duracionSeg + FLOW_B.duracionSeg) / 2),
    intencionPositivaPct: (FLOW_A.intencionPositivaPct + FLOW_B.intencionPositivaPct) / 2,
    costoPorLlamada: Math.round((FLOW_A.costoPorLlamada + FLOW_B.costoPorLlamada) / 2),
  };

  const contactRate = raw.intentos > 0 ? (raw.contestada / raw.intentos) * 100 : 0;

  const resultados = [
    { key: 'contestada', label: 'Contestada', count: raw.contestada },
    { key: 'buzon', label: 'Buzón de voz', count: raw.buzon },
    { key: 'noContesta', label: 'No contesta', count: raw.noContesta },
    { key: 'invalido', label: 'Número inválido', count: raw.invalido },
  ];

  return { ...raw, contactRate, resultados };
}
