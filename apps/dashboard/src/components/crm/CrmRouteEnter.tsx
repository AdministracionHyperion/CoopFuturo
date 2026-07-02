'use client';

import { usePathname } from 'next/navigation';
import { type CSSProperties, type ReactNode } from 'react';
import { useCrmMotionRun, useReplayCrmEnter } from '@/components/crm/CrmMotionProvider';
import styles from './crm-motion.module.css';

export function CrmRouteEnter({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const runId = useCrmMotionRun();
  const ref = useReplayCrmEnter(styles.pageActive ?? 'pageActive', runId);
  const fullBleed = pathname.startsWith('/crm/conversaciones');

  return (
    <div
      ref={ref}
      className={`${styles.page} ${fullBleed ? styles.pageFullBleed : ''}`}
      data-crm-path={pathname}
      data-crm-run={runId}
    >
      <div
        key={`${pathname}-${runId}`}
        className={`${styles.pageInner} ${fullBleed ? styles.pageInnerFullBleed : ''}`}
      >
        {children}
      </div>
    </div>
  );
}

export function CrmBuild({
  children,
  className = '',
  delayStep,
}: {
  children: ReactNode;
  className?: string;
  delayStep?: number;
}) {
  const style =
    delayStep != null
      ? ({ ['--crm-delay' as string]: `${delayStep * 0.07}s` } as CSSProperties)
      : undefined;

  return (
    <div className={`${styles.build} ${className}`} style={style}>
      {children}
    </div>
  );
}

export function CrmStagger({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`${styles.stagger} ${className}`}>{children}</div>;
}
