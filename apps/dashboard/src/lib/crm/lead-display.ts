import { demoConversationsByPhone, getDemoThread } from '@/lib/crm/demo-conversations';
import type { LeadRow } from '@/utils/supabase/types';

function startOfLocalDay(d: Date): number {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
}

/** Etiqueta relativa: Hoy, Ayer o fecha corta. */
export function formatMessageWhen(iso: string | null | undefined): string {
  if (!iso) return 'Hoy';

  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return 'Hoy';

  const now = new Date();
  const dayDiff = Math.round((startOfLocalDay(now) - startOfLocalDay(date)) / 86_400_000);

  if (dayDiff <= 0) return 'Hoy';
  if (dayDiff === 1) return 'Ayer';
  return date.toLocaleDateString('es-CO', { day: 'numeric', month: 'short' });
}

export function getLastMessageDisplay(lead: LeadRow): { preview: string; whenLabel: string } {
  const scripted = demoConversationsByPhone[lead.phone];
  const thread = getDemoThread(lead);
  const lastInThread = thread[thread.length - 1];
  const lastInbound = [...thread].reverse().find((m) => m.direction === 'inbound');

  let preview = '';
  if (scripted?.length) {
    preview = scripted[scripted.length - 1].text;
  } else {
    preview =
      lead.last_message_preview?.trim() ||
      lastInbound?.text ||
      (lastInThread?.id !== 'empty' ? lastInThread?.text : '') ||
      '';
  }

  if (!preview) {
    preview = 'Sin mensajes aún';
  }

  const whenLabel = formatMessageWhen(lead.last_message_at ?? lead.updated_at);

  return { preview, whenLabel };
}
