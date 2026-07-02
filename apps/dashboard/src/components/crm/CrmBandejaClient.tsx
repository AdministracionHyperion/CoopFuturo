'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useMemo, useState, useTransition } from 'react';
import { CrmStagger } from '@/components/crm/CrmRouteEnter';
import motion from '@/components/crm/crm-motion.module.css';
import { flowLabel } from '@/lib/crm/demo-conversations';
import { getLastMessageDisplay } from '@/lib/crm/lead-display';
import { takeClient } from '@/lib/crm/take-client';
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

import { CrmContactAvatar } from '@/components/crm/CrmContactAvatar';

function isHot(status: string): boolean {
  return status === 'caliente' || status === 'respondio';
}

type Props = {
  leads: LeadRow[];
  errorMessage?: string | null;
};

export function CrmBandejaClient({ leads: initialLeads, errorMessage }: Props) {
  const router = useRouter();
  const [leads, setLeads] = useState(initialLeads);
  const [selectedId, setSelectedId] = useState<number | null>(initialLeads[0]?.id ?? null);
  const [takeError, setTakeError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    setLeads(initialLeads);
    setSelectedId((prev) => {
      if (prev && initialLeads.some((l) => l.id === prev)) return prev;
      return initialLeads[0]?.id ?? null;
    });
  }, [initialLeads]);

  const selected = useMemo(
    () => leads.find((l) => l.id === selectedId) ?? null,
    [leads, selectedId]
  );

  const selectedMessage = selected ? getLastMessageDisplay(selected) : null;

  const hotCount = leads.filter((l) => isHot(l.status)).length;

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'hot' | 'caliente' | 'respondio'>('all');

  const filteredLeads = useMemo(() => {
    const q = search.trim().toLowerCase();
    return leads.filter((lead) => {
      if (statusFilter === 'caliente' && lead.status !== 'caliente') return false;
      if (statusFilter === 'respondio' && lead.status !== 'respondio') return false;
      if (statusFilter === 'hot' && !isHot(lead.status)) return false;
      if (!q) return true;
      const haystack = `${lead.name} ${lead.phone} ${lead.universidad ?? ''}`.toLowerCase();
      return haystack.includes(q);
    });
  }, [leads, search, statusFilter]);

  useEffect(() => {
    if (selectedId && filteredLeads.some((l) => l.id === selectedId)) return;
    setSelectedId(filteredLeads[0]?.id ?? null);
  }, [filteredLeads, selectedId]);

  function handleTakeClient() {
    if (!selected) return;
    setTakeError(null);
    startTransition(async () => {
      const result = await takeClient(selected.id);
      if (!result.ok) {
        setTakeError(result.error ?? 'No se pudo tomar el cliente.');
        return;
      }
      const next = leads.filter((l) => l.id !== selected.id);
      setLeads(next);
      setSelectedId(next.filter((l) => {
        const q = search.trim().toLowerCase();
        if (statusFilter === 'caliente' && l.status !== 'caliente') return false;
        if (statusFilter === 'respondio' && l.status !== 'respondio') return false;
        if (statusFilter === 'hot' && !isHot(l.status)) return false;
        if (q && !`${l.name} ${l.phone} ${l.universidad ?? ''}`.toLowerCase().includes(q)) return false;
        return true;
      })[0]?.id ?? null);
      router.refresh();
      router.push('/crm/clientes');
    });
  }

  return (
    <div className={styles.wrap}>
      <CrmStagger className={styles.heroStats}>
        <div className={styles.heroStatPrimary}>
          <span className={styles.heroStatLabel}>Leads en bandeja</span>
          <span className={styles.heroStatNumber}>{leads.length}</span>
          <span className={styles.heroStatHint}>Contactos activos para gestionar hoy</span>
        </div>
        <div className={`${styles.heroStatPrimary} ${styles.heroStatHot}`}>
          <span className={styles.heroStatLabel}>Calientes / respondieron</span>
          <span className={styles.heroStatNumber}>{hotCount}</span>
          <span className={styles.heroStatHint}>Prioridad alta · requieren respuesta</span>
        </div>
      </CrmStagger>

      {errorMessage ? (
        <div className={`${styles.alertError} ${motion.build}`} role="alert">
          No pudimos cargar la bandeja. Intenta de nuevo en unos minutos.
        </div>
      ) : null}

      {leads.length === 0 ? (
        <div className={`${styles.empty} ${motion.build}`}>
          <p className={styles.emptyTitle}>Bandeja vacía</p>
          <p className={styles.emptyText}>
            No hay clientes sin asignar en este momento. Los que tomes aparecerán en Mis clientes.
          </p>
        </div>
      ) : (
        <div className={styles.splitLayout}>
          <div className={`${styles.listColumn} ${motion.buildLeft}`}>
            <div className={styles.listToolbar}>
              <label className={`${styles.searchWrap} ${motion.animSearch}`}>
                <svg className={styles.searchIcon} width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
                  <circle cx="11" cy="11" r="8" />
                  <path d="m21 21-4.3-4.3" />
                </svg>
                <input
                  type="search"
                  className={styles.searchInput}
                  placeholder="Buscar por nombre, teléfono o universidad…"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  aria-label="Buscar en bandeja"
                />
              </label>
              <div className={`${styles.filterRow} ${motion.filterStagger}`} role="group" aria-label="Filtrar por estado">
                {(
                  [
                    ['all', 'Todos'],
                    ['hot', 'Prioridad'],
                    ['caliente', 'Caliente'],
                    ['respondio', 'Respondió'],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    className={`${styles.filterChip} ${statusFilter === key ? styles.filterChipActive : ''}`}
                    onClick={() => setStatusFilter(key)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <p className={styles.listToolbarMeta}>
                {filteredLeads.length} de {leads.length} contactos
              </p>
            </div>

            <div className={`${styles.leadList} ${motion.cardCascade}`}>
              {filteredLeads.length === 0 ? (
                <p className={styles.noResults}>Ningún contacto coincide con tu búsqueda o filtro.</p>
              ) : (
                filteredLeads.map((lead) => {
                  const hot = lead.status === 'caliente';
                  const active = lead.id === selectedId;
                  const lastMsg = getLastMessageDisplay(lead);
                  return (
                    <button
                      key={lead.id}
                      type="button"
                      className={`${styles.leadCard} ${active ? styles.leadCardActive : ''} ${hot ? styles.leadCardHot : ''}`}
                      onClick={() => setSelectedId(lead.id)}
                    >
                      {hot ? <span className={styles.hotPulse} aria-hidden /> : null}
                      <div className={styles.leadCardTop}>
                        <CrmContactAvatar name={lead.name} phone={lead.phone} size="md" />
                        <div className={styles.leadCardHead}>
                          <span className={styles.leadName}>{lead.name}</span>
                          <span className={styles.leadPhone}>{lead.phone}</span>
                        </div>
                        <span
                          className={`${styles.statusBadge} ${styles[`status_${lead.status}`] ?? ''} ${hot ? styles.statusPulse : ''}`}
                        >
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
                })
              )}
            </div>
          </div>

          {selected ? (
            <aside className={`${styles.profilePanel} ${motion.buildRight}`}>
              <div className={styles.profileHeader}>
                <CrmContactAvatar
                  name={selected.name}
                  phone={selected.phone}
                  size="lg"
                  hot={selected.status === 'caliente'}
                />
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

              {takeError ? (
                <p className={styles.takeError} role="alert">
                  {takeError}
                </p>
              ) : null}

              <div className={styles.profileActions}>
                <button
                  type="button"
                  className={`${styles.ctaTake} ${styles.ctaTakePulse}`}
                  onClick={handleTakeClient}
                  disabled={pending}
                >
                  <span className={styles.ctaTakeIcon} aria-hidden>
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                      <circle cx="9" cy="7" r="4" />
                      <path d="M19 8v6M22 11h-6" />
                    </svg>
                  </span>
                  <span className={styles.ctaTakeText}>
                    {pending ? 'Asignando…' : 'Tomar cliente'}
                    {!pending ? <small>Quedará en Mis clientes</small> : null}
                  </span>
                </button>

                {isHot(selected.status) ? (
                  <Link href={`/crm/conversaciones?lead=${selected.id}`} className={`${styles.ctaConversation} ${motion.animCta} ${motion.animCtaDelay}`}>
                    Ir a conversación
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M5 12h14M13 5l7 7-7 7" />
                    </svg>
                  </Link>
                ) : (
                  <p className={styles.profileMuted}>Este contacto aún no tiene chat prioritario.</p>
                )}
              </div>
            </aside>
          ) : null}
        </div>
      )}
    </div>
  );
}
