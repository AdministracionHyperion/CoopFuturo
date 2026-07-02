import { DashboardShell } from '@/components/dashboard/DashboardShell';

export default function LegacyShellLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <DashboardShell>
      <section className="legacy-module">{children}</section>
    </DashboardShell>
  );
}
