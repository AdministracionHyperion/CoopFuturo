import { CrmWhatsAppChat } from '@/components/crm/CrmWhatsAppChat';
import { fetchMisClientes } from '@/lib/crm/fetch-leads';

export const dynamic = 'force-dynamic';

type PageProps = {
  searchParams: Promise<{ lead?: string }>;
};

export default async function CrmConversationsPage({ searchParams }: PageProps) {
  const params = await searchParams;
  const leadParam = params.lead ? Number.parseInt(params.lead, 10) : null;
  const initialLeadId = leadParam && !Number.isNaN(leadParam) ? leadParam : null;

  const { leads, needsLogin } = await fetchMisClientes();

  return (
    <CrmWhatsAppChat
      leads={leads}
      initialLeadId={initialLeadId}
      needsLogin={needsLogin}
    />
  );
}
