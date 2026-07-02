'use client';

import { KpiTile } from '@/components/dashboard/KpiTile';
import { RankingList } from '@/components/dashboard/RankingList';
import { TiltCard } from '@/components/dashboard/TiltCard';
import { Reveal } from '@/components/dashboard/Reveal';
import { ASESORES_MOCK, getAsesoresSummary } from '@/lib/mock/asesores';
import styles from '@/components/dashboard/dashboard-page.module.css';

const ICONS = {
  users: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
      <path d="M16 3.13a4 4 0 0 1 0 7.75" />
    </svg>
  ),
  inbox: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 12h-6l-2 3-2-3H2" />
      <path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" />
    </svg>
  ),
  clock: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <polyline points="12 6 12 12 16 14" />
    </svg>
  ),
  target: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <circle cx="12" cy="12" r="6" />
      <circle cx="12" cy="12" r="2" />
    </svg>
  ),
};

export default function AsesoresPage() {
  const summary = getAsesoresSummary();

  return (
    <div className={styles.page}>
      <div className={styles.kpiGrid}>
        <KpiTile label="Asesores activos" value={summary.activeAdvisors} icon={ICONS.users} accent="green" />
        <KpiTile label="Leads tomados" value={summary.leadsTakenTotal} icon={ICONS.inbox} accent="blue" delta={4.8} />
        <KpiTile label="Tiempo medio 1ª respuesta" value={summary.avgFirstResponse} decimals={1} suffix=" min" icon={ICONS.clock} accent="teal" delta={-3.2} />
        <KpiTile label="Tasa de cierre promedio" value={summary.avgCloseRate} decimals={1} suffix="%" icon={ICONS.target} accent="coral" delta={2.1} />
      </div>

      <div>
        <h2 className={styles.sectionTitle}>Ranking de asesores</h2>
        <p className={styles.sectionSubtitle}>Ordenado por leads tomados en el periodo.</p>
      </div>

      <Reveal>
        <TiltCard className={styles.panel} glow={false} tilt={false}>
          <RankingList advisors={ASESORES_MOCK} />
        </TiltCard>
      </Reveal>

      <p className={styles.demoNote}>
        Datos de demostración. Se calculará cruzando <code>leads.assigned_advisor_id</code>, <code>taken_at</code> y{' '}
        <code>lead_events</code> en la fase 4 del plan del dashboard.
      </p>
    </div>
  );
}
