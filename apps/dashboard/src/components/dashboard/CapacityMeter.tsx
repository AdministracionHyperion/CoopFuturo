'use client';

import { motion } from 'framer-motion';
import styles from './capacity-meter.module.css';

function statusFor(pct: number): 'ok' | 'warn' | 'risk' {
  if (pct >= 90) return 'risk';
  if (pct >= 70) return 'warn';
  return 'ok';
}

export function CapacityMeter({
  label,
  used,
  limit,
  unit = '',
}: {
  label: string;
  used: number;
  limit: number;
  unit?: string;
}) {
  const pct = Math.min((used / limit) * 100, 100);
  const status = statusFor(pct);

  return (
    <div className={styles.row}>
      <div className={styles.head}>
        <span className={styles.label}>{label}</span>
        <span className={`${styles.badge} ${styles[status]}`}>{pct.toFixed(0)}%</span>
      </div>
      <div className={styles.track}>
        <motion.div
          className={`${styles.fill} ${styles[status]}`}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }}
        />
      </div>
      <span className={styles.detail}>
        {used.toLocaleString('es-CO')} / {limit.toLocaleString('es-CO')} {unit}
      </span>
    </div>
  );
}
