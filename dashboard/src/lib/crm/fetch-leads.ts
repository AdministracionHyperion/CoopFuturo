import { createClient } from '@/utils/supabase/server';
import { createServiceClient } from '@/utils/supabase/service';
import type { LeadRow } from '@/utils/supabase/types';

const LEAD_SELECT =
  'id, name, phone, flow, status, cupo_preaprobado, universidad, unread_count, last_message_preview, last_message_at, assigned_advisor_id, created_at, updated_at';

export async function fetchBandejaLeads(): Promise<{ leads: LeadRow[]; errorMessage: string | null }> {
  let leads: LeadRow[] = [];
  let errorMessage: string | null = null;

  try {
    const service = createServiceClient();
    const supabase = service ?? (await createClient());

    const { data, error } = await supabase
      .from('leads')
      .select(LEAD_SELECT)
      .is('assigned_advisor_id', null)
      .in('status', ['caliente', 'respondio', 'interesado', 'whatsapp_enviado'])
      .order('updated_at', { ascending: false })
      .limit(50);

    if (error) errorMessage = error.message;
    else leads = (data ?? []) as LeadRow[];
  } catch (err) {
    errorMessage = err instanceof Error ? err.message : 'Error de carga';
  }

  return { leads, errorMessage };
}

export async function fetchMisClientes(): Promise<{
  leads: LeadRow[];
  errorMessage: string | null;
  needsLogin: boolean;
}> {
  let leads: LeadRow[] = [];
  let errorMessage: string | null = null;
  let needsLogin = false;

  try {
    const authClient = await createClient();
    const {
      data: { user },
    } = await authClient.auth.getUser();

    const service = createServiceClient();
    const supabase = service ?? authClient;

    let query = supabase
      .from('leads')
      .select(LEAD_SELECT)
      .not('assigned_advisor_id', 'is', null)
      .in('status', ['en_gestion', 'ganado', 'perdido', 'caliente', 'respondio'])
      .order('updated_at', { ascending: false })
      .limit(50);

    if (user) {
      query = query.eq('assigned_advisor_id', user.id);
    } else if (service) {
      // Demo local: mostrar asignados aunque la sesión no esté activa en el servidor.
    } else {
      needsLogin = true;
      return { leads: [], errorMessage: null, needsLogin };
    }

    const { data, error } = await query;
    if (error) errorMessage = error.message;
    else leads = (data ?? []) as LeadRow[];
  } catch (err) {
    errorMessage = err instanceof Error ? err.message : 'Error de carga';
  }

  return { leads, errorMessage, needsLogin };
}
