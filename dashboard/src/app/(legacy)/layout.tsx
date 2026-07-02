import Link from 'next/link';

export default function LegacyShellLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="app-container legacy-theme">
      <aside className="sidebar">
        <div className="sidebar-logo">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 2L2 7l10 5 10-5-10-5z" />
            <path d="M2 17l10 5 10-5" />
            <path d="M2 12l10 5 10-5" />
          </svg>
          CoopFuturo
        </div>
        <nav className="sidebar-nav">
          <Link href="/metrics" className="nav-link">
            Métricas (legacy)
          </Link>
          <Link href="/chat" className="nav-link">
            Chat (legacy)
          </Link>
          <Link href="/templates" className="nav-link">
            Plantillas (legacy)
          </Link>
          <Link href="/campaigns" className="nav-link">
            Campañas (legacy)
          </Link>
          <Link href="/settings" className="nav-link">
            Configuración (legacy)
          </Link>
        </nav>
      </aside>
      <main className="main-content">{children}</main>
    </div>
  );
}
