'use client';

import Link from 'next/link';
import { useMemo, useState } from 'react';
import { CrmContactAvatar } from '@/components/crm/CrmContactAvatar';
import { CrmStagger } from '@/components/crm/CrmRouteEnter';
import motion from '@/components/crm/crm-motion.module.css';
import { flowLabel } from '@/lib/crm/demo-conversations';
import { getLastMessageDisplay } from '@/lib/crm/lead-display';
import type { LeadRow } from '@/utils/supabase/types';
import styles from './crm-inbox.module.css';

const statusLabels: Record<string, string> = {
  nuevo: 'Nuevo',
  llamado: 'Llamado',
  interesado: 'Interesado',
  whatsapp_enviado: 'WhatsApp enviado',
  respondio: 'Respondió',
  caliente: 'Caliente',
  en_gestion: 'En gestión',
  ganado: 'Ganado',
  perdido: 'Perdido',
};

function formatMoney(value: number | null): string {
  if (value == null) return 'No registrado';
  return new Intl.NumberFormat('es-CO', {
    style: 'currency',
    currency: 'COP',
    maximumFractionDigits: 0,
  }).format(value);
}

type Props = {
  leads: LeadRow[];
  errorMessage?: string | null;
  needsLogin?: boolean;
};

export function CrmClientesClient({ leads, errorMessage, needsLogin }: Props) {
  const [selectedId, setSelectedId] = useState<number | null>(leads[0]?.id ?? null);

  const selected = useMemo(
    () => leads.find((l) => l.id === selectedId) ?? null,
    [leads, selectedId]
  );

  const selectedMessage = selected ? getLastMessageDisplay(selected) : null;
  const enGestionCount = leads.filter((l) => l.status === 'en_gestion').length;

  return (
    <div className={styles.wrap}>
      <CrmStagger className={styles.heroStats}>
        <div className={styles.heroStatPrimary}>
          <span className={styles.heroStatLabel}>Mis clientes</span>
          <span className={styles.heroStatNumber}>{leads.length}</span>
          <span className={styles.heroStatHint}>Asignados a ti desde la bandeja</span>
        </div>
        <div className={`${styles.heroStatPrimary} ${styles.heroStatHot}`}>
          <span className={styles.heroStatLabel}>En gestión</span>
          <span className={styles.heroStatNumber}>{enGestionCount}</span>
          <span className={styles.heroStatHint}>Seguimiento activo</span>
        </div>
      </CrmStagger>

      {needsLogin ? (
        <div className={`${styles.alertError} ${motion.build}`} role="alert">
          Inicia sesión para ver los clientes que has tomado.
        </div>
      ) : null}

      {errorMessage ? (
        <div className={`${styles.alertError} ${motion.build}`} role="alert">
          No pudimos cargar tus clientes. Intenta de nuevo en unos minutos.
        </div>
      ) : null}

      {leads.length === 0 ? (
        <div className={`${styles.empty} ${motion.build}`}>
          <p className={styles.emptyTitle}>Aún no tienes clientes asignados</p>
          <p className={styles.emptyText}>
            Ve a la bandeja, elige un contacto y pulsa <strong>Tomar cliente</strong>. Aparecerán aquí al instante.
          </p>
          <Link href="/crm" className={styles.emptyLink}>
            Ir a bandeja
          </Link>
        </div>
      ) : (
        <div className={styles.splitLayout}>
          <div className={`${styles.listColumn} ${motion.buildLeft}`}>
            <div className={`${styles.leadList} ${motion.cardCascade}`}>
            {leads.map((lead) => {
              const active = lead.id === selectedId;
              const lastMsg = getLastMessageDisplay(lead);
              return (
                <button
                  key={lead.id}
                  type="button"
                  className={`${styles.leadCard} ${active ? styles.leadCardActive : ''} ${styles.leadCardOwned}`}
                  onClick={() => setSelectedId(lead.id)}
                >
                  <div className={styles.leadCardTop}>
                    <CrmContactAvatar name={lead.name} phone={lead.phone} size="md" />
                    <div className={styles.leadCardHead}>
                      <span className={styles.leadName}>{lead.name}</span>
                      <span className={styles.leadPhone}>{lead.phone}</span>
                    </div>
                    <span className={`${styles.statusBadge} ${styles[`status_${lead.status}`] ?? ''}`}>
                      {statusLabels[lead.status] ?? lead.status}
                    </span>
                  </div>
                  <div className={styles.leadCardMeta}>
                    <span>{flowLabel(lead.flow)}</span>
                    <span>{lead.universidad ?? 'Universidad por confirmar'}</span>
                  </div>
                  <p className={styles.leadCardSnippet}>
                    {lastMsg.preview} · <strong>{lastMsg.whenLabel}</strong>
                  </p>
                </button>
              );
            })}
            </div>
          </div>

          {selected ? (
            <aside className={`${styles.profilePanel} ${motion.buildRight}`}>
              <div className={styles.profileHeader}>
                <CrmContactAvatar name={selected.name} phone={selected.phone} size="lg" />
                <div>
                  <h2 className={styles.profileName}>{selected.name}</h2>
                  <p className={styles.profilePhone}>{selected.phone}</p>
                </div>
              </div>

              <dl className={`${styles.profileFields} ${motion.profileStagger}`}>
                <div>
                  <dt>Estado</dt>
                  <dd>
                    <span className={`${styles.statusBadge} ${styles[`status_${selected.status}`] ?? ''}`}>
                      {statusLabels[selected.status] ?? selected.status}
                    </span>
                  </dd>
                </div>
                <div>
                  <dt>Campaña</dt>
                  <dd>{flowLabel(selected.flow)}</dd>
                </div>
                <div>
                  <dt>Universidad</dt>
                  <dd>{selected.universidad ?? 'Por confirmar'}</dd>
                </div>
                <div>
                  <dt>Cupo preaprobado</dt>
                  <dd>{formatMoney(selected.cupo_preaprobado)}</dd>
                </div>
                <div className={styles.profileMessageRow}>
                  <dt>Último mensaje</dt>
                  <dd>
                    <span className={styles.profileMessageText}>{selectedMessage?.preview}</span>
                    <span className={styles.profileMessageWhen}>{selectedMessage?.whenLabel}</span>
                  </dd>
                </div>
              </dl>

              <div className={styles.profileActions}>
                <Link href={`/crm/conversaciones?lead=${selected.id}`} className={`${styles.ctaConversation} ${motion.animCta}`}>
                  Ir a conversación
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M5 12h14M13 5l7 7-7 7" />
                  </svg>
                </Link>
              </div>
            </aside>
          ) : null}
        </div>
      )}
    </div>
  );
}
