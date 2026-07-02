'use client';

import { KpiTile } from '@/components/dashboard/KpiTile';
import { CapacityMeter } from '@/components/dashboard/CapacityMeter';
import { AlertList } from '@/components/dashboard/AlertList';
import { TiltCard } from '@/components/dashboard/TiltCard';
import { Reveal } from '@/components/dashboard/Reveal';
import { getOperativoMock } from '@/lib/mock/operativo';
import styles from '@/components/dashboard/dashboard-page.module.css';

const ICONS = {
  queue: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="8" y1="6" x2="21" y2="6" />
      <line x1="8" y1="12" x2="21" y2="12" />
      <line x1="8" y1="18" x2="21" y2="18" />
      <line x1="3" y1="6" x2="3.01" y2="6" />
      <line x1="3" y1="12" x2="3.01" y2="12" />
      <line x1="3" y1="18" x2="3.01" y2="18" />
    </svg>
  ),
  activity: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
    </svg>
  ),
  phone: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z" />
    </svg>
  ),
  bell: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.73 21a2 2 0 0 1-3.46 0" />
    </svg>
  ),
};

export default function OperativoPage() {
  const data = getOperativoMock();
  const activeAlerts = data.alertas.filter((alert) => alert.severity !== 'ok').length;

  return (
    <div className={styles.page}>
      <div className={styles.kpiGrid}>
        <KpiTile label="Cola de envío pendiente" value={data.colaPendiente} icon={ICONS.queue} accent="amber" delta={8.3} />
        <KpiTile
          label="Llamadas en curso"
          value={data.llamadasConcurrentes}
          suffix={` / ${data.llamadasLimite}`}
          icon={ICONS.phone}
          accent="blue"
        />
        <KpiTile
          label="Capacidad WhatsApp usada"
          value={(data.whatsappUsado / data.whatsappLimite) * 100}
          decimals={1}
          suffix="%"
          icon={ICONS.activity}
          accent="teal"
        />
        <KpiTile label="Alertas activas" value={activeAlerts} icon={ICONS.bell} accent="coral" />
      </div>

      <div className={styles.twoCol}>
        <Reveal>
          <TiltCard className={styles.panel} glow={false} tilt={false}>
            <h2 className={styles.sectionTitle}>Capacidad del día</h2>
            <p className={styles.sectionSubtitle}>Consumo frente a los límites de cada proveedor.</p>
            <div className={styles.panelBody} style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
              <CapacityMeter label="WhatsApp — conversaciones (24h)" used={data.whatsappUsado} limit={data.whatsappLimite} />
              <CapacityMeter label="ElevenLabs — llamadas concurrentes" used={data.llamadasConcurrentes} limit={data.llamadasLimite} />
            </div>
          </TiltCard>
        </Reveal>

        <Reveal delay={0.08}>
          <TiltCard className={styles.panel} glow={false} tilt={false}>
            <h2 className={styles.sectionTitle}>Alertas</h2>
            <p className={styles.sectionSubtitle}>Umbrales de riesgo y estado de calidad en tiempo real.</p>
            <div className={styles.panelBody}>
              <AlertList items={data.alertas} />
            </div>
          </TiltCard>
        </Reveal>
      </div>

      <p className={styles.demoNote}>
        Datos de demostración. Requiere lectura en vivo de las APIs de Meta y ElevenLabs — fase 6 del plan del dashboard.
      </p>
    </div>
  );
}
