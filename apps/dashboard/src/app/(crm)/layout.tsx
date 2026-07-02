import { CrmMotionProvider } from '@/components/crm/CrmMotionProvider';
import { CrmRouteEnter } from '@/components/crm/CrmRouteEnter';
import { DashboardShell } from '@/components/dashboard/DashboardShell';

export default function CrmLayout({ children }: { children: React.ReactNode }) {
  return (
    <CrmMotionProvider>
      <DashboardShell>
        <CrmRouteEnter>{children}</CrmRouteEnter>
      </DashboardShell>
    </CrmMotionProvider>
  );
}
