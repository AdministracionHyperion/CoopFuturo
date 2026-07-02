'use client';

import { createContext, useContext, useLayoutEffect, useRef, type ReactNode } from 'react';
import { usePathname } from 'next/navigation';

const CrmMotionRunContext = createContext('');

export function useCrmMotionRun() {
  return useContext(CrmMotionRunContext);
}

export function CrmMotionProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname() ?? '';

  return <CrmMotionRunContext.Provider value={pathname}>{children}</CrmMotionRunContext.Provider>;
}

/** Reinicia animaciones CSS en un nodo (quitar/añadir clase activa + reflow). */
export function useReplayCrmEnter(activeClass: string, runId: string) {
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
