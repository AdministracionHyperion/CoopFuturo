'use client';

import { motion } from 'framer-motion';
import styles from './ranking-list.module.css';

export type AdvisorRow = {
  id: string;
  name: string;
  leadsTaken: number;
  firstResponseMin: number;
  closeRate: number;
};

function initials(name: string): string {
  return name
    .split(' ')
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase();
}

export function RankingList({ advisors }: { advisors: AdvisorRow[] }) {
  const maxLeads = Math.max(...advisors.map((advisor) => advisor.leadsTaken), 1);

  return (
    <ul className={styles.list}>
      {advisors.map((advisor, index) => (
        <motion.li
          key={advisor.id}
          className={styles.row}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: index * 0.07 }}
        >
          <span className={styles.avatar}>{initials(advisor.name)}</span>
          <div className={styles.info}>
            <div className={styles.infoHead}>
              <span className={styles.name}>{advisor.name}</span>
              <span className={styles.leads}>{advisor.leadsTaken} leads</span>
            </div>
            <div className={styles.track}>
              <motion.div
                className={styles.fill}
                initial={{ width: 0 }}
                animate={{ width: `${(advisor.leadsTaken / maxLeads) * 100}%` }}
                transition={{ duration: 0.8, delay: index * 0.07, ease: [0.16, 1, 0.3, 1] }}
              />
            </div>
          </div>
          <div className={styles.stats}>
            <span>{advisor.firstResponseMin} min 1ª resp.</span>
            <span>{advisor.closeRate.toFixed(0)}% cierre</span>
          </div>
        </motion.li>
      ))}
    </ul>
  );
}
