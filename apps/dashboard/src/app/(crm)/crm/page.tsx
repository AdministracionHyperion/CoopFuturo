import { CrmBandejaClient } from '@/components/crm/CrmBandejaClient';
import { fetchBandejaLeads } from '@/lib/crm/fetch-leads';

export const dynamic = 'force-dynamic';

export default async function CrmInboxPage() {
  const { leads, errorMessage } = await fetchBandejaLeads();
  return <CrmBandejaClient leads={leads} errorMessage={errorMessage} />;
}
