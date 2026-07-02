import { bandejaLeads, misClientesLeads } from "@/lib/crm/demo-leads";
import type { LeadRow } from "@/utils/supabase/types";

function cloneLeads(leads: LeadRow[]): LeadRow[] {
  return leads.map((lead) => ({ ...lead }));
}

export async function fetchBandejaLeads(): Promise<{
  leads: LeadRow[];
  errorMessage: string | null;
}> {
  return {
    leads: cloneLeads(bandejaLeads),
    errorMessage: null,
  };
}

export async function fetchMisClientes(): Promise<{
  leads: LeadRow[];
  errorMessage: string | null;
  needsLogin: boolean;
}> {
  return {
    leads: cloneLeads(misClientesLeads),
    errorMessage: null,
    needsLogin: false,
  };
}
