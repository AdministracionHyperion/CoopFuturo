'use client';

import { motion } from 'framer-motion';
import styles from './alert-list.module.css';

export type AlertItem = {
  id: string;
  severity: 'ok' | 'warn' | 'risk';
  title: string;
  detail: string;
};

const SEVERITY_LABEL: Record<AlertItem['severity'], string> = {
  ok: 'Normal',
  warn: 'Atención',
  risk: 'Crítico',
};

export function AlertList({ items }: { items: AlertItem[] }) {
  return (
    <ul className={styles.list}>
      {items.map((item, index) => (
        <motion.li
          key={item.id}
          className={styles.item}
          initial={{ opacity: 0, x: -8 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: index * 0.07 }}
        >
          <span className={`${styles.dot} ${styles[item.severity]}`} aria-hidden />
          <div className={styles.body}>
            <p className={styles.title}>{item.title}</p>
            <p className={styles.detail}>{item.detail}</p>
          </div>
          <span className={`${styles.tag} ${styles[item.severity]}`}>{SEVERITY_LABEL[item.severity]}</span>
        </motion.li>
      ))}
    </ul>
  );
}
