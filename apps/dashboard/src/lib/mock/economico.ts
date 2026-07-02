// Datos de demostracion; requiere tabla de costos unitarios real (ver DASHBOARD_HANDOFF.md fase 5).
export function getEconomicoMock() {
  const costoTotalCampana = 4_820_000;
  const leadsCalientes = 2380;
  const desembolsos = 930;

  return {
    costoTotalCampana,
    costoPorLeadCaliente: Math.round(costoTotalCampana / leadsCalientes),
    costoPorDesembolso: Math.round(costoTotalCampana / desembolsos),
    roiEstimado: 3.4,
    comparativoCanal: [
      { key: 'llamada', label: 'Costo por contacto — Llamada', count: 2400 },
      { key: 'whatsapp', label: 'Costo por contacto — WhatsApp', count: 850 },
    ],
  };
}
