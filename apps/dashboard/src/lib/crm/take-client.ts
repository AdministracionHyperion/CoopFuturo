'use server';

import { revalidatePath } from 'next/cache';
import { createClient } from '@/utils/supabase/server';
import { createServiceClient } from '@/utils/supabase/service';

export async function takeClient(leadId: number): Promise<{ ok: boolean; error?: string }> {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  const actorId = user?.id;

  if (!actorId) {
    return { ok: false, error: 'Inicia sesión para tomar un cliente.' };
  }

  const { data: lead, error: fetchError } = await supabase
    .from('leads')
    .select('id, status, assigned_advisor_id')
    .eq('id', leadId)
    .maybeSingle();

  if (fetchError || !lead) {
    return { ok: false, error: 'No encontramos este cliente.' };
  }

  if (lead.assigned_advisor_id && lead.assigned_advisor_id !== actorId) {
    return { ok: false, error: 'Otro asesor ya tomó este cliente.' };
  }

  if (lead.assigned_advisor_id === actorId && lead.status === 'en_gestion') {
    revalidatePath('/crm');
    revalidatePath('/crm/clientes');
    return { ok: true };
  }

  const now = new Date().toISOString();

  const { error: updateError } = await supabase
    .from('leads')
    .update({
      assigned_advisor_id: actorId,
      taken_at: now,
      status: 'en_gestion',
    })
    .eq('id', leadId);

  if (updateError) {
    const service = createServiceClient();
    if (service && process.env.NODE_ENV === 'development') {
      const { error: serviceError } = await service
        .from('leads')
        .update({
          assigned_advisor_id: actorId,
          taken_at: now,
          status: 'en_gestion',
        })
        .eq('id', leadId);
      if (serviceError) {
        return { ok: false, error: updateError.message };
      }
    } else {
      return { ok: false, error: updateError.message };
    }
  }

  const { error: rpcError } = await supabase.rpc('transition_lead_status', {
    p_lead_id: leadId,
    p_to_status: 'en_gestion',
    p_event_type: 'lead_taken',
    p_actor_id: actorId,
    p_payload: {},
  });

  if (rpcError && process.env.NODE_ENV === 'development') {
    // La asignación ya quedó; el RPC es solo auditoría.
  }

  revalidatePath('/crm');
  revalidatePath('/crm/clientes');

  return { ok: true };
}
