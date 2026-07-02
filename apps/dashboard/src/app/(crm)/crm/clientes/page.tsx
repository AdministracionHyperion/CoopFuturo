import { CrmClientesClient } from '@/components/crm/CrmClientesClient';
import { fetchMisClientes } from '@/lib/crm/fetch-leads';

export const dynamic = 'force-dynamic';

export default async function CrmClientesPage() {
  const { leads, errorMessage, needsLogin } = await fetchMisClientes();

  return (
    <CrmClientesClient leads={leads} errorMessage={errorMessage} needsLogin={needsLogin} />
  );
}
