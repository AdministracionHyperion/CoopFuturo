'use client';

import { motion } from 'framer-motion';
import styles from './flow-toggle.module.css';

export type FlowValue = 'all' | 'A' | 'B';

const OPTIONS: { value: FlowValue; label: string }[] = [
  { value: 'all', label: 'Todos' },
  { value: 'A', label: 'Flujo A' },
  { value: 'B', label: 'Flujo B' },
];

export function FlowToggle({ value, onChange }: { value: FlowValue; onChange: (value: FlowValue) => void }) {
  const activeIndex = OPTIONS.findIndex((option) => option.value === value);

  return (
    <div className={styles.toggle} role="tablist" aria-label="Filtrar por flujo">
      <motion.div
        className={styles.pill}
        animate={{ x: `${activeIndex * 100}%` }}
        transition={{ type: 'spring', stiffness: 400, damping: 32 }}
        style={{ width: `${100 / OPTIONS.length}%` }}
      />
      {OPTIONS.map((option) => (
        <button
          key={option.value}
          role="tab"
          type="button"
          aria-selected={option.value === value}
          className={`${styles.option} ${option.value === value ? styles.optionActive : ''}`}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
