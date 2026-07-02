import type { AdvisorRow } from '@/components/dashboard/RankingList';

// Datos de demostracion mientras se conecta Supabase (ver DASHBOARD_HANDOFF.md fase 4).
export const ASESORES_MOCK: AdvisorRow[] = [
  { id: 'camila', name: 'Camila Ríos', leadsTaken: 320, firstResponseMin: 8, closeRate: 34 },
  { id: 'andres', name: 'Andrés Mejía', leadsTaken: 285, firstResponseMin: 11, closeRate: 29 },
  { id: 'laura', name: 'Laura Gómez', leadsTaken: 260, firstResponseMin: 6, closeRate: 41 },
  { id: 'diego', name: 'Diego Torres', leadsTaken: 240, firstResponseMin: 14, closeRate: 22 },
  { id: 'valentina', name: 'Valentina Cruz', leadsTaken: 210, firstResponseMin: 9, closeRate: 31 },
  { id: 'santiago', name: 'Santiago Ruiz', leadsTaken: 185, firstResponseMin: 12, closeRate: 26 },
];

export function getAsesoresSummary() {
  const leadsTakenTotal = ASESORES_MOCK.reduce((sum, advisor) => sum + advisor.leadsTaken, 0);
  const avgFirstResponse = ASESORES_MOCK.reduce((sum, advisor) => sum + advisor.firstResponseMin, 0) / ASESORES_MOCK.length;
  const avgCloseRate = ASESORES_MOCK.reduce((sum, advisor) => sum + advisor.closeRate, 0) / ASESORES_MOCK.length;

  return {
    activeAdvisors: ASESORES_MOCK.length,
    leadsTakenTotal,
    avgFirstResponse,
    avgCloseRate,
  };
}
