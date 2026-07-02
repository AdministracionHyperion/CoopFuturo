'use client';

import Image from 'next/image';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { type ReactNode } from 'react';
import { CrmMotionProvider, useCrmMotionRun } from '@/components/crm/CrmMotionProvider';
import { CrmRouteEnter } from '@/components/crm/CrmRouteEnter';
import motion from '@/components/crm/crm-motion.module.css';
import styles from './crm-shell.module.css';

type NavItem = {
  href: string;
  label: string;
  icon: ReactNode;
  badge?: number;
};

const navItems: NavItem[] = [
  {
    href: '/crm',
    label: 'Bandeja',
    icon: (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
        <path d="M22 12h-6l-2 3-2-3H2" />
        <path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" />
      </svg>
    ),
  },
  {
    href: '/crm/clientes',
    label: 'Mis clientes',
    icon: (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
        <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
        <circle cx="9" cy="7" r="4" />
        <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
        <path d="M16 3.13a4 4 0 0 1 0 7.75" />
      </svg>
    ),
  },
  {
    href: '/crm/conversaciones',
    label: 'Conversaciones',
    icon: (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
    ),
  },
];

const pageMeta: { match: (path: string) => boolean; title: string; eyebrow: string }[] = [
  {
    match: (p) => p === '/crm',
    title: 'Bandeja de oportunidades',
    eyebrow: 'Plataforma PULSO',
  },
  {
    match: (p) => p.startsWith('/crm/clientes'),
    title: 'Mis clientes',
    eyebrow: 'Cartera asignada',
  },
  {
    match: (p) => p.startsWith('/crm/conversaciones'),
    title: 'Conversaciones WhatsApp',
    eyebrow: 'Canal asesor',
  },
];

function resolvePageMeta(pathname: string) {
  return (
    pageMeta.find((m) => m.match(pathname)) ?? pageMeta[0] ?? {
      title: 'CRM',
      eyebrow: 'CoopFuturo',
      match: () => true,
    }
  );
}

function isActive(pathname: string, href: string): boolean {
  if (href === '/crm') return pathname === '/crm';
  return pathname === href || pathname.startsWith(`${href}/`);
}

function CrmShellInner({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const runId = useCrmMotionRun();
  const meta = resolvePageMeta(pathname);

  return (
    <div className={styles.shell}>
      <aside className={`${styles.sidebar} ${motion.shellSidebar}`}>
        <div className={styles.sidebarInner}>
          <Link href="/crm" className={`${styles.brand} ${motion.shellBrand}`}>
            <Image
              src="/brand/logocoopfuturo.jpg"
              alt="CoopFuturo"
              width={40}
              height={40}
              className={styles.brandLogo}
            />
            <div className={styles.brandText}>
              <span className={styles.brandName}>CoopFuturo</span>
              <span className={styles.brandTag}>CRM Asesores</span>
            </div>
          </Link>

          <nav className={styles.nav} aria-label="Menú principal">
            {navItems.map((item) => {
              const active = isActive(pathname, item.href);
              return (
                <Link
                  key={active ? `${item.href}-${runId}` : item.href}
                  href={item.href}
                  className={`${styles.navLink} ${active ? motion.navLinkReplay : motion.shellNavItem} ${active ? styles.navLinkActive : ''}`}
                >
                  <span className={styles.navIcon}>{item.icon}</span>
                  <span className={styles.navLabel}>{item.label}</span>
                  {item.badge ? <span className={styles.navBadge}>{item.badge}</span> : null}
                </Link>
              );
            })}
          </nav>

          <div className={`${styles.sidebarFooter} ${motion.shellFooter}`}>
            <div className={styles.userCard}>
              <div className={styles.userAvatar} aria-hidden>
                CA
              </div>
              <div className={styles.userMeta}>
                <span className={styles.userName}>Asesor</span>
                <span className={styles.userRole}>Sesión demo</span>
              </div>
            </div>
            <Link href="/" className={styles.logoutLink}>
              Cerrar sesión
            </Link>
          </div>
        </div>
      </aside>

      <div className={styles.main}>
        <header key={`topbar-${runId}`} className={`${styles.topbar} ${motion.topbarEnter}`}>
          <div>
            <p className={styles.topbarEyebrow}>{meta.eyebrow}</p>
            <h1 className={`${styles.topbarTitle} ${motion.topbarTitlePop}`}>{meta.title}</h1>
          </div>
          <div className={styles.topbarStatus}>
            <span className={styles.statusDot} aria-hidden />
            Canal WhatsApp · demo
          </div>
        </header>
        <div
          key={`content-${runId}`}
          className={`${styles.content} ${pathname.startsWith('/crm/conversaciones') ? styles.contentFullBleed : ''}`}
        >
          <CrmRouteEnter>{children}</CrmRouteEnter>
        </div>
      </div>
    </div>
  );
}

export function CrmShell({ children }: { children: ReactNode }) {
  return (
    <CrmMotionProvider>
      <CrmShellInner>{children}</CrmShellInner>
    </CrmMotionProvider>
  );
}
