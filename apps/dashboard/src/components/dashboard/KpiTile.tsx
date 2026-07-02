'use client';

import type { ReactNode } from 'react';
import { useCountUp } from '@/lib/useCountUp';
import { TiltCard } from './TiltCard';
import styles from './kpi-tile.module.css';

type Accent = 'green' | 'teal' | 'amber' | 'coral' | 'blue';

export function KpiTile({
  label,
  value,
  suffix = '',
  decimals = 0,
  delta,
  deltaLabel = 'vs. semana pasada',
  icon,
  accent = 'green',
}: {
  label: string;
  value: number;
  suffix?: string;
  decimals?: number;
  delta?: number;
  deltaLabel?: string;
  icon: ReactNode;
  accent?: Accent;
}) {
  const animated = useCountUp(value);
  const displayValue = decimals > 0 ? animated.toFixed(decimals) : Math.round(animated).toLocaleString('es-CO');
  const positive = (delta ?? 0) >= 0;

  return (
    <TiltCard className={styles.tile}>
      <div className={styles.header}>
        <span className={`${styles.icon} ${styles[accent]}`}>{icon}</span>
        {delta !== undefined ? (
          <span className={`${styles.delta} ${positive ? styles.deltaUp : styles.deltaDown}`}>
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
              {positive ? <polyline points="18 15 12 9 6 15" /> : <polyline points="6 9 12 15 18 9" />}
            </svg>
            {Math.abs(delta).toFixed(1)}%
          </span>
        ) : null}
      </div>
      <p className={styles.value}>
        {displayValue}
        {suffix}
      </p>
      <p className={styles.label}>{label}</p>
      {delta !== undefined ? <p className={styles.deltaLabel}>{deltaLabel}</p> : null}
    </TiltCard>
  );
}
