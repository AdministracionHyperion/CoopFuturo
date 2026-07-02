'use client';

import { motion } from 'framer-motion';
import styles from './funnel-chart.module.css';

export type FunnelStage = {
  key: string;
  label: string;
  count: number;
};

export function FunnelChart({ stages, showConversion = true }: { stages: FunnelStage[]; showConversion?: boolean }) {
  const maxCount = Math.max(...stages.map((stage) => stage.count), 1);

  return (
    <div className={styles.funnel}>
      {stages.map((stage, index) => {
        const widthPct = Math.max((stage.count / maxCount) * 100, 4);
        const previous = stages[index - 1];
        const conversionPct = showConversion && previous && previous.count > 0 ? (stage.count / previous.count) * 100 : null;
        const previousLabel = previous?.label.toLowerCase() ?? '';

        return (
          <div key={stage.key} className={styles.row}>
            <div className={styles.rowHead}>
              <span className={styles.rowLabel}>{stage.label}</span>
              <span className={styles.rowCount}>{stage.count.toLocaleString('es-CO')}</span>
            </div>
            <div className={styles.track}>
              <motion.div
                className={styles.bar}
                initial={{ width: 0 }}
                animate={{ width: `${widthPct}%` }}
                transition={{ duration: 0.9, delay: index * 0.09, ease: [0.16, 1, 0.3, 1] }}
              >
                <span className={styles.shimmer} aria-hidden />
              </motion.div>
            </div>
            {conversionPct !== null ? (
              <motion.span
                className={styles.conversion}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: index * 0.09 + 0.5 }}
              >
                {conversionPct.toFixed(0)}% continuó desde {previousLabel}
              </motion.span>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
