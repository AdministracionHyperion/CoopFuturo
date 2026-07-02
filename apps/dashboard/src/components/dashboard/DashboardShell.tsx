'use client';

import Image from 'next/image';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { Magnetic } from './Magnetic';
import { Scene3D } from './Scene3D';
import styles from './dashboard-shell.module.css';

type NavSection = 'Direccion' | 'Asesores' | 'Operacion';
type DemoRoleId = 'direccion' | 'asesor' | 'operaciones';

type NavItem = {
  href: string;
  label: string;
  section: NavSection;
  roles: DemoRoleId[];
  eyebrow: string;
  title: string;
  icon: ReactNode;
  live?: boolean;
};

const navItems: NavItem[] = [
  {
    href: '/dashboard/embudo',
    label: 'Embudo',
    section: 'Direccion',
    roles: ['direccion'],
    eyebrow: 'Conversion',
    title: 'Embudo de conversion',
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
    section: 'Direccion',
    roles: ['direccion'],
    eyebrow: 'Telefonia',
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
    section: 'Direccion',
    roles: ['direccion'],
    eyebrow: 'Mensajeria',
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
    section: 'Direccion',
    roles: ['direccion'],
    eyebrow: 'Desempeno',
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
    label: 'Economico',
    section: 'Direccion',
    roles: ['direccion'],
    eyebrow: 'ROI',
    title: 'Economico',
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
    section: 'Direccion',
    roles: ['direccion'],
    eyebrow: 'Tiempo real',
    title: 'Monitor operativo',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
      </svg>
    ),
  },
  {
    href: '/crm',
    label: 'Bandeja',
    section: 'Asesores',
    roles: ['asesor'],
    eyebrow: 'CRM asesor',
    title: 'Bandeja de oportunidades',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M22 12h-6l-2 3-2-3H2" />
        <path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" />
      </svg>
    ),
  },
  {
    href: '/crm/clientes',
    label: 'Mis clientes',
    section: 'Asesores',
    roles: ['asesor'],
    eyebrow: 'Cartera asignada',
    title: 'Mis clientes',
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
    href: '/crm/conversaciones',
    label: 'Conversaciones',
    section: 'Asesores',
    roles: ['asesor'],
    eyebrow: 'Canal asesor',
    title: 'Conversaciones WhatsApp',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
    ),
  },
  {
    href: '/metrics',
    label: 'Metricas',
    section: 'Operacion',
    roles: ['operaciones'],
    eyebrow: 'Operacion',
    title: 'Metricas operativas',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M3 3v18h18" />
        <path d="m19 9-5 5-4-4-3 3" />
      </svg>
    ),
  },
  {
    href: '/campaigns',
    label: 'Campanas',
    section: 'Operacion',
    roles: ['operaciones'],
    eyebrow: 'Outbound',
    title: 'Campanas CoopFuturo',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M4 11a8 8 0 0 1 8-8h1" />
        <path d="M20 13a8 8 0 0 1-8 8h-1" />
        <path d="m8 7-4 4 4 4" />
        <path d="m16 17 4-4-4-4" />
      </svg>
    ),
  },
  {
    href: '/chat',
    label: 'Chat',
    section: 'Operacion',
    roles: ['operaciones'],
    eyebrow: 'WhatsApp',
    title: 'Chat operativo',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
    ),
  },
  {
    href: '/templates',
    label: 'Plantillas',
    section: 'Operacion',
    roles: ['operaciones'],
    eyebrow: 'Mensajes',
    title: 'Plantillas WhatsApp',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <path d="M14 2v6h6" />
        <path d="M16 13H8" />
        <path d="M16 17H8" />
        <path d="M10 9H8" />
      </svg>
    ),
  },
  {
    href: '/settings',
    label: 'Config',
    section: 'Operacion',
    roles: ['operaciones'],
    eyebrow: 'Integraciones',
    title: 'Configuracion Meta',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="3" />
        <path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6 1.7 1.7 0 0 0-.4 1.1V21a2 2 0 1 1-4 0v-.09A1.7 1.7 0 0 0 8.6 19.4a1.7 1.7 0 0 0-1.88.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1 1.7 1.7 0 0 0-1.1-.4H3a2 2 0 1 1 0-4h.09A1.7 1.7 0 0 0 4.6 8.6a1.7 1.7 0 0 0-.34-1.88l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6 1.7 1.7 0 0 0 .4-1.1V3a2 2 0 1 1 4 0v.09A1.7 1.7 0 0 0 15 4.6a1.7 1.7 0 0 0 1.88-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.7 1.7 0 0 0 19.4 9c.22.37.59.6 1 .6h.6a2 2 0 1 1 0 4h-.09A1.7 1.7 0 0 0 19.4 15z" />
      </svg>
    ),
  },
];

const sectionLabels: NavSection[] = ['Direccion', 'Asesores', 'Operacion'];
const operationPaths = new Set(['/metrics', '/chat', '/templates', '/campaigns', '/settings']);
const roleProfiles: Record<DemoRoleId, { name: string; initials: string; status: string }> = {
  direccion: { name: 'Direccion', initials: 'DI', status: 'Panel administrativo' },
  asesor: { name: 'Asesor', initials: 'AS', status: 'Vista asesor' },
  operaciones: { name: 'Operaciones', initials: 'OP', status: 'Modulos operativos' },
};

function isActive(pathname: string, href: string): boolean {
  if (href === '/crm') return pathname === '/crm';
  return pathname === href || pathname.startsWith(`${href}/`);
}

function isDemoRoleId(value: string | null): value is DemoRoleId {
  return value === 'direccion' || value === 'asesor' || value === 'operaciones';
}

function inferRoleId(pathname: string): DemoRoleId {
  if (pathname.startsWith('/crm')) {
    return 'asesor';
  }

  if (operationPaths.has(pathname)) {
    return 'operaciones';
  }

  return 'direccion';
}

export function DashboardShell({ children }: { children: ReactNode }) {
  const pathname = usePathname() ?? '/dashboard/embudo';
  const [storedRole, setStoredRole] = useState<DemoRoleId | null>(null);
  const roleId = storedRole ?? inferRoleId(pathname);
  const role = roleProfiles[roleId];
  const visibleNavItems = useMemo(
    () => navItems.filter((item) => item.roles.includes(roleId)),
    [roleId]
  );
  const active = navItems.find((item) => isActive(pathname, item.href)) ?? navItems[0]!;
  const fullBleed = pathname.startsWith('/crm/conversaciones');

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      const nextRole = window.localStorage.getItem('pulso-demo-role');
      if (isDemoRoleId(nextRole)) {
        setStoredRole(nextRole);
      }
    });

    return () => window.cancelAnimationFrame(frame);
  }, []);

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

        <nav className={styles.nav} aria-label="Modulos de PULSO">
          {sectionLabels.map((section) => {
            const sectionItems = visibleNavItems.filter((item) => item.section === section);
            if (sectionItems.length === 0) return null;

            return (
              <div className={styles.navSection} key={section}>
                <p className={styles.navSectionTitle}>{section}</p>
                {sectionItems.map((item) => {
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
              </div>
            );
          })}
        </nav>

        <div className={styles.sidebarFooter}>
          <div className={styles.userCard}>
            <span className={styles.userAvatar} aria-hidden>
              {role.initials}
            </span>
            <span className={styles.userMeta}>
              <span className={styles.userName}>{role.name}</span>
              <span className={styles.userRole}>{role.status}</span>
            </span>
          </div>
          <Link href="/" className={styles.footerLink}>
            Cerrar sesion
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
              <p className={styles.topbarEyebrow}>Plataforma PULSO / {active.eyebrow}</p>
              <h1 className={styles.topbarTitle}>{active.title}</h1>
            </motion.div>
          </AnimatePresence>
          <div className={styles.topbarStatus}>
            <span className={`${styles.statusDot} ${active.live ? styles.statusDotLive : ''}`} aria-hidden />
            {active.live ? 'Conectado a Supabase' : role.status}
          </div>
        </header>

        <motion.div
          key={pathname}
          className={`${styles.content} ${fullBleed ? styles.contentFullBleed : ''}`}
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
