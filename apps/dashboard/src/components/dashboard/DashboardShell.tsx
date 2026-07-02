'use client';

import Image from 'next/image';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { Magnetic } from './Magnetic';
import { Scene3D } from './Scene3D';
import styles from './dashboard-shell.module.css';

type NavItem = {
  href: string;
  label: string;
  eyebrow: string;
  title: string;
  icon: ReactNode;
  live?: boolean;
};

const navItems: NavItem[] = [
  {
    href: '/dashboard/embudo',
    label: 'Embudo',
    eyebrow: 'Conversión',
    title: 'Embudo de conversión',
    live: true,
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M4 4h16l-6.5 7.5v6.5l-3 1.5v-8z" />
      </svg>
    ),
  },
  {
    href: '/dashboard/llamadas',
    label: 'Llamadas',
    eyebrow: 'Telefonía',
    title: 'Llamadas',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z" />
      </svg>
    ),
  },
  {
    href: '/dashboard/whatsapp',
    label: 'WhatsApp',
    eyebrow: 'Mensajería',
    title: 'WhatsApp',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M21 11.5a8.38 8.38 0 0 1-4.9 7.63 8.5 8.5 0 0 1-9.05-1.15L3 21l1.9-4.9a8.38 8.38 0 0 1-1.15-9.05A8.5 8.5 0 0 1 12.5 3h.5a8.48 8.48 0 0 1 8 8v.5z" />
      </svg>
    ),
  },
  {
    href: '/dashboard/asesores',
    label: 'Asesores',
    eyebrow: 'Desempeño',
    title: 'Asesores',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
        <circle cx="9" cy="7" r="4" />
        <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
        <path d="M16 3.13a4 4 0 0 1 0 7.75" />
      </svg>
    ),
  },
  {
    href: '/dashboard/economico',
    label: 'Económico',
    eyebrow: 'ROI',
    title: 'Económico',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M21 12V7H5a2 2 0 0 1 0-4h14v4" />
        <path d="M3 5v14a2 2 0 0 0 2 2h16v-5" />
        <path d="M18 12a2 2 0 0 0 0 4h4v-4z" />
      </svg>
    ),
  },
  {
    href: '/dashboard/operativo',
    label: 'Monitor',
    eyebrow: 'Tiempo real',
    title: 'Monitor operativo',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
      </svg>
    ),
  },
];

function isActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function DashboardShell({ children }: { children: ReactNode }) {
  const pathname = usePathname() ?? '/dashboard/embudo';
  const active = navItems.find((item) => isActive(pathname, item.href)) ?? navItems[0]!;

  return (
    <div className={styles.shell}>
      <div className={styles.mesh} aria-hidden />
      <Scene3D />

      <motion.aside
        className={styles.sidebar}
        initial={{ opacity: 0, x: -24 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
      >
        <Link href="/dashboard/embudo" className={styles.brand}>
          <Image src="/brand/logocoopfuturo.jpg" alt="CoopFuturo" width={38} height={38} className={styles.brandLogo} />
          <div className={styles.brandText}>
            <span className={styles.brandName}>CoopFuturo</span>
            <span className={styles.brandTag}>Dashboard PULSO</span>
          </div>
        </Link>

        <nav className={styles.nav} aria-label="Módulos del dashboard">
          {navItems.map((item) => {
            const itemActive = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`${styles.navLink} ${itemActive ? styles.navLinkActive : ''}`}
              >
                {itemActive ? (
                  <motion.span
                    layoutId="dash-nav-pill"
                    className={styles.navPill}
                    transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                  />
                ) : null}
                <Magnetic strength={4}>
                  <span className={styles.navIcon}>{item.icon}</span>
                  <span className={styles.navLabel}>{item.label}</span>
                </Magnetic>
              </Link>
            );
          })}
        </nav>

        <div className={styles.sidebarFooter}>
          <Link href="/crm" className={styles.footerLink}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M19 12H5" />
              <path d="M12 19l-7-7 7-7" />
            </svg>
            Ir al CRM de asesores
          </Link>
        </div>
      </motion.aside>

      <div className={styles.main}>
        <header className={styles.topbar}>
          <AnimatePresence mode="wait">
            <motion.div
              key={active.href}
              initial={{ opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 6 }}
              transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            >
              <p className={styles.topbarEyebrow}>Plataforma PULSO · {active.eyebrow}</p>
              <h1 className={styles.topbarTitle}>{active.title}</h1>
            </motion.div>
          </AnimatePresence>
          <div className={styles.topbarStatus}>
            <span className={`${styles.statusDot} ${active.live ? styles.statusDotLive : ''}`} aria-hidden />
            {active.live ? 'Conectado a Supabase' : 'Datos de demostración'}
          </div>
        </header>

        <motion.div
          key={pathname}
          className={styles.content}
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
        >
          {children}
        </motion.div>
      </div>
    </div>
  );
}
