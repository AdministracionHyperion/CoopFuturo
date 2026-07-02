'use client';

import { motion } from 'framer-motion';
import { useCountUp } from '@/lib/useCountUp';
import styles from './outcome-split.module.css';

export function OutcomeSplit({ won, lost }: { won: number; lost: number }) {
  const total = won + lost || 1;
  const wonPct = (won / total) * 100;
  const animatedWon = useCountUp(won);
  const animatedLost = useCountUp(lost);

  return (
    <div className={styles.wrap}>
      <div className={styles.bar}>
        <motion.div
          className={styles.won}
          initial={{ width: 0 }}
          animate={{ width: `${wonPct}%` }}
          transition={{ duration: 1, ease: [0.16, 1, 0.3, 1] }}
        />
        <motion.div
          className={styles.lost}
          initial={{ width: 0 }}
          animate={{ width: `${100 - wonPct}%` }}
          transition={{ duration: 1, ease: [0.16, 1, 0.3, 1] }}
        />
      </div>
      <div className={styles.legend}>
        <div className={styles.legendItem}>
          <span className={`${styles.dot} ${styles.dotWon}`} />
          <span>Ganado</span>
          <strong>{Math.round(animatedWon).toLocaleString('es-CO')}</strong>
        </div>
        <div className={styles.legendItem}>
          <span className={`${styles.dot} ${styles.dotLost}`} />
          <span>Perdido</span>
          <strong>{Math.round(animatedLost).toLocaleString('es-CO')}</strong>
        </div>
      </div>
    </div>
  );
}
