import type { AlertItem } from '@/components/dashboard/AlertList';

// Datos de demostracion; requiere lectura en vivo de las APIs de Meta y ElevenLabs (ver DASHBOARD_HANDOFF.md fase 6).
export function getOperativoMock() {
  return {
    colaPendiente: 214,
    whatsappUsado: 6810,
    whatsappLimite: 10000,
    llamadasConcurrentes: 18,
    llamadasLimite: 25,
    alertas: [
      {
        id: 'a1',
        severity: 'warn' as const,
        title: 'Capacidad WhatsApp al 68%',
        detail: 'Quedan 3.190 conversaciones disponibles en la ventana de 24h.',
      },
      {
        id: 'a2',
        severity: 'ok' as const,
        title: 'Calidad de cuenta: Green',
        detail: 'Sin bloqueos activos de Meta en las últimas 24h.',
      },
      {
        id: 'a3',
        severity: 'risk' as const,
        title: 'Cola de envío creciendo',
        detail: '214 leads esperando envío hace más de 15 minutos.',
      },
    ] satisfies AlertItem[],
  };
}
