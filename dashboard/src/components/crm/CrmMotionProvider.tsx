'use client';

import { createContext, useContext, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { usePathname } from 'next/navigation';

const CrmMotionRunContext = createContext(0);

export function useCrmMotionRun() {
  return useContext(CrmMotionRunContext);
}

export function CrmMotionProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [runId, setRunId] = useState(0);

  useLayoutEffect(() => {
    setRunId((n) => n + 1);
  }, [pathname]);

  return <CrmMotionRunContext.Provider value={runId}>{children}</CrmMotionRunContext.Provider>;
}

/** Reinicia animaciones CSS en un nodo (quitar/añadir clase activa + reflow). */
export function useReplayCrmEnter(activeClass: string, runId: number) {
  const ref = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;

    el.classList.remove(activeClass);
    void el.offsetHeight;

    const frame = window.requestAnimationFrame(() => {
      el.classList.add(activeClass);
    });

    return () => window.cancelAnimationFrame(frame);
  }, [runId, activeClass]);

  return ref;
}
