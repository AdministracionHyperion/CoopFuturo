'use client';

import { KpiTile } from '@/components/dashboard/KpiTile';
import { FunnelChart } from '@/components/dashboard/FunnelChart';
import { TiltCard } from '@/components/dashboard/TiltCard';
import { Reveal } from '@/components/dashboard/Reveal';
import { getEconomicoMock } from '@/lib/mock/economico';
import styles from '@/components/dashboard/dashboard-page.module.css';

const ICONS = {
  wallet: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12V7H5a2 2 0 0 1 0-4h14v4" />
      <path d="M3 5v14a2 2 0 0 0 2 2h16v-5" />
      <path d="M18 12a2 2 0 0 0 0 4h4v-4z" />
    </svg>
  ),
  flame: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z" />
    </svg>
  ),
  check: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 6 7 17l-5-5" />
    </svg>
  ),
  trend: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="23 6 13.5 15.5 8.5 10.5 1 18" />
      <polyline points="17 6 23 6 23 12" />
    </svg>
  ),
};

export default function EconomicoPage() {
  const data = getEconomicoMock();

  return (
    <div className={styles.page}>
      <div className={styles.kpiGrid}>
        <KpiTile label="Costo total de campaña" value={data.costoTotalCampana} suffix=" COP" icon={ICONS.wallet} accent="green" />
        <KpiTile label="Costo por lead caliente" value={data.costoPorLeadCaliente} suffix=" COP" icon={ICONS.flame} accent="coral" delta={-4.1} />
        <KpiTile label="Costo por desembolso" value={data.costoPorDesembolso} suffix=" COP" icon={ICONS.check} accent="blue" delta={-2.7} />
        <KpiTile label="ROI estimado" value={data.roiEstimado} decimals={1} suffix="x" icon={ICONS.trend} accent="teal" delta={5.5} />
      </div>

      <div>
        <h2 className={styles.sectionTitle}>Costo por canal</h2>
        <p className={styles.sectionSubtitle}>Comparativo de costo por contacto entre llamada y WhatsApp.</p>
      </div>

      <Reveal>
        <TiltCard className={styles.panel} glow={false} tilt={false}>
          <FunnelChart stages={data.comparativoCanal} showConversion={false} />
        </TiltCard>
      </Reveal>

      <p className={styles.demoNote}>
        Datos de demostración. Requiere una tabla de costos unitarios (llamada, conversación WhatsApp) por definir con
        operaciones — fase 5 del plan del dashboard.
      </p>
    </div>
  );
}
