'use client';

import { useMemo, useState } from 'react';
import { KpiTile } from '@/components/dashboard/KpiTile';
import { FlowToggle, type FlowValue } from '@/components/dashboard/FlowToggle';
import { FunnelChart } from '@/components/dashboard/FunnelChart';
import { TiltCard } from '@/components/dashboard/TiltCard';
import { Reveal } from '@/components/dashboard/Reveal';
import { getLlamadasMock } from '@/lib/mock/llamadas';
import styles from '@/components/dashboard/dashboard-page.module.css';

const ICONS = {
  phone: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z" />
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
  wallet: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12V7H5a2 2 0 0 1 0-4h14v4" />
      <path d="M3 5v14a2 2 0 0 0 2 2h16v-5" />
      <path d="M18 12a2 2 0 0 0 0 4h4v-4z" />
    </svg>
  ),
};

export default function LlamadasPage() {
  const [flow, setFlow] = useState<FlowValue>('all');
  const data = useMemo(() => getLlamadasMock(flow), [flow]);

  return (
    <div className={styles.page}>
      <div className={styles.kpiGrid}>
        <KpiTile label="Llamadas realizadas" value={data.intentos} icon={ICONS.phone} accent="green" delta={3.1} />
        <KpiTile
          label="Tasa de contactabilidad"
          value={data.contactRate}
          suffix="%"
          decimals={1}
          icon={ICONS.target}
          accent="blue"
          delta={2.4}
        />
        <KpiTile label="Duración media" value={data.duracionSeg} suffix=" seg" icon={ICONS.clock} accent="teal" />
        <KpiTile
          label="Costo por llamada"
          value={data.costoPorLlamada}
          suffix=" COP"
          icon={ICONS.wallet}
          accent="coral"
          delta={-1.6}
        />
      </div>

      <div className={styles.toolbar}>
        <div>
          <h2 className={styles.sectionTitle}>Resultado de las llamadas</h2>
          <p className={styles.sectionSubtitle}>Distribución de intentos según lo reportado por el agente de voz.</p>
        </div>
        <FlowToggle value={flow} onChange={setFlow} />
      </div>

      <Reveal>
        <TiltCard className={styles.panel} glow={false} tilt={false}>
          <FunnelChart stages={data.resultados} showConversion={false} />
        </TiltCard>
      </Reveal>

      <p className={styles.demoNote}>
        Datos de demostración. Duración, costo e intención positiva llegarán vía{' '}
        <code>POST /api/webhooks/elevenlabs</code> en la fase 2 del plan del dashboard.
      </p>
    </div>
  );
}
