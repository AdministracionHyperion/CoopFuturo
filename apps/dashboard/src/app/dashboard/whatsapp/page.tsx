'use client';

import { useMemo, useState } from 'react';
import { KpiTile } from '@/components/dashboard/KpiTile';
import { FlowToggle, type FlowValue } from '@/components/dashboard/FlowToggle';
import { FunnelChart } from '@/components/dashboard/FunnelChart';
import { CapacityMeter } from '@/components/dashboard/CapacityMeter';
import { TiltCard } from '@/components/dashboard/TiltCard';
import { Reveal } from '@/components/dashboard/Reveal';
import { getWhatsappMock } from '@/lib/mock/whatsapp';
import styles from '@/components/dashboard/dashboard-page.module.css';

const ICONS = {
  message: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 11.5a8.38 8.38 0 0 1-4.9 7.63 8.5 8.5 0 0 1-9.05-1.15L3 21l1.9-4.9a8.38 8.38 0 0 1-1.15-9.05A8.5 8.5 0 0 1 12.5 3h.5a8.48 8.48 0 0 1 8 8v.5z" />
    </svg>
  ),
  check: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 6 7 17l-5-5" />
      <path d="m22 10-7.5 7.5L13 16" />
    </svg>
  ),
  eye: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
      <circle cx="12" cy="12" r="3" />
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

const QUALITY_LABEL = { green: 'Green · sin restricciones', yellow: 'Yellow · en observación', red: 'Red · restringida' };

export default function WhatsappPage() {
  const [flow, setFlow] = useState<FlowValue>('all');
  const data = useMemo(() => getWhatsappMock(flow), [flow]);

  return (
    <div className={styles.page}>
      <div className={styles.kpiGrid}>
        <KpiTile label="Mensajes enviados" value={data.enviado} icon={ICONS.message} accent="green" delta={5.2} />
        <KpiTile
          label="Tasa de entrega"
          value={data.deliveryRate}
          suffix="%"
          decimals={1}
          icon={ICONS.check}
          accent="blue"
          delta={0.6}
        />
        <KpiTile
          label="Tasa de lectura"
          value={data.readRate}
          suffix="%"
          decimals={1}
          icon={ICONS.eye}
          accent="teal"
          delta={1.9}
        />
        <KpiTile label="Costo por conversación" value={data.costoPorConversacion} suffix=" COP" icon={ICONS.wallet} accent="coral" delta={-2.3} />
      </div>

      <div className={styles.toolbar}>
        <div>
          <h2 className={styles.sectionTitle}>Embudo de entrega</h2>
          <p className={styles.sectionSubtitle}>Recorrido del mensaje desde el envío hasta la respuesta del contacto.</p>
        </div>
        <FlowToggle value={flow} onChange={setFlow} />
      </div>

      <div className={styles.twoCol}>
        <Reveal>
          <TiltCard className={styles.panel} glow={false} tilt={false}>
            <FunnelChart stages={data.stages} />
          </TiltCard>
        </Reveal>

        <Reveal delay={0.08}>
          <TiltCard className={styles.panel} glow={false} tilt={false}>
            <h2 className={styles.sectionTitle}>Capacidad y calidad</h2>
            <p className={styles.sectionSubtitle}>Estado de la cuenta de WhatsApp Business ante Meta.</p>
            <div className={styles.panelBody}>
              <CapacityMeter label="Conversaciones (ventana 24h)" used={data.enviado} limit={data.tierLimit} />
            </div>
            <p style={{ marginTop: '1rem', fontSize: '0.82rem', color: 'var(--coop-title)' }}>
              Calidad de cuenta: <strong>{QUALITY_LABEL[data.quality]}</strong>
            </p>
          </TiltCard>
        </Reveal>
      </div>

      <p className={styles.demoNote}>
        Datos de demostración. Tier de capacidad y calidad Green/Yellow/Red llegarán vía la API de Meta en la fase 3 del
        plan del dashboard.
      </p>
    </div>
  );
}
