'use client';

import { useEffect, useState } from 'react';
import { KpiTile } from '@/components/dashboard/KpiTile';
import { FlowToggle, type FlowValue } from '@/components/dashboard/FlowToggle';
import { FunnelChart, type FunnelStage } from '@/components/dashboard/FunnelChart';
import { OutcomeSplit } from '@/components/dashboard/OutcomeSplit';
import { TiltCard } from '@/components/dashboard/TiltCard';
import { Reveal } from '@/components/dashboard/Reveal';
import styles from '@/components/dashboard/dashboard-page.module.css';

const ICONS = {
  leads: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
      <path d="M16 3.13a4 4 0 0 1 0 7.75" />
    </svg>
  ),
  contact: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
      <polyline points="22 4 12 14.01 9 11.01" />
    </svg>
  ),
  hot: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z" />
    </svg>
  ),
  close: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <circle cx="12" cy="12" r="6" />
      <circle cx="12" cy="12" r="2" />
    </svg>
  ),
};

type FunnelData = {
  stages: FunnelStage[];
  won: number;
  lost: number;
  totalLeads: number;
  hotLeads: number;
  contactRate: number;
  closeRate: number;
};

export default function EmbudoPage() {
  const [flow, setFlow] = useState<FlowValue>('all');
  const [data, setData] = useState<FunnelData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const query = flow === 'all' ? '' : `?flow=${flow}`;

    fetch(`/api/dashboard/funnel${query}`, { signal: controller.signal })
      .then((res) => res.json())
      .then((json) => {
        if (json.error) throw new Error(json.error);
        setData(json);
        setError(null);
      })
      .catch((err) => {
        if (err.name !== 'AbortError') setError(err.message || 'No se pudo cargar el embudo');
      });

    return () => controller.abort();
  }, [flow]);

  if (error) {
    return (
      <div className={styles.page}>
        <p className={styles.demoNote}>Error al cargar el embudo: {error}</p>
      </div>
    );
  }

  if (!data) {
    return (
      <div className={styles.page}>
        <p className={styles.sectionSubtitle}>Cargando embudo…</p>
      </div>
    );
  }

  return (
    <div className={styles.page}>
      <div className={styles.kpiGrid}>
        <KpiTile label="Leads totales" value={data.totalLeads} icon={ICONS.leads} accent="green" />
        <KpiTile
          label="Tasa de contacto"
          value={data.contactRate}
          suffix="%"
          decimals={1}
          icon={ICONS.contact}
          accent="blue"
        />
        <KpiTile label="Leads calientes (cola)" value={data.hotLeads} icon={ICONS.hot} accent="coral" />
        <KpiTile
          label="Tasa de cierre"
          value={data.closeRate}
          suffix="%"
          decimals={1}
          icon={ICONS.close}
          accent="teal"
        />
      </div>

      <div className={styles.toolbar}>
        <div>
          <h2 className={styles.sectionTitle}>Embudo por etapa</h2>
          <p className={styles.sectionSubtitle}>Recorrido de leads desde el primer contacto hasta la gestión activa.</p>
        </div>
        <FlowToggle value={flow} onChange={setFlow} />
      </div>

      <Reveal>
        <TiltCard className={styles.panel} glow={false} tilt={false}>
          <FunnelChart stages={data.stages} />
        </TiltCard>
      </Reveal>

      <Reveal delay={0.08}>
        <TiltCard className={styles.panel} glow={false} tilt={false}>
          <h2 className={styles.sectionTitle}>Resultado final</h2>
          <p className={styles.sectionSubtitle}>Desenlace de los leads que llegaron a gestión activa.</p>
          <div className={styles.panelBody} style={{ maxWidth: '26rem' }}>
            <OutcomeSplit won={data.won} lost={data.lost} />
          </div>
        </TiltCard>
      </Reveal>

      <p className={styles.demoNote}>
        Datos en vivo desde Supabase (<code>leads</code> / <code>lead_events</code>). &quot;Leads calientes&quot; muestra la
        cola actual sin resolver, no el acumulado histórico.
      </p>
    </div>
  );
}
