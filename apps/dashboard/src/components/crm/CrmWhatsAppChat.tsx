'use client';

import Link from 'next/link';
import { useMemo, useState } from 'react';
import { CrmContactAvatar } from '@/components/crm/CrmContactAvatar';
import motion from '@/components/crm/crm-motion.module.css';
import { getDemoThread } from '@/lib/crm/demo-conversations';
import { getLastMessageDisplay } from '@/lib/crm/lead-display';
import type { LeadRow } from '@/utils/supabase/types';
import styles from './crm-chat.module.css';

type Props = {
  leads: LeadRow[];
  initialLeadId: number | null;
  needsLogin?: boolean;
};

export function CrmWhatsAppChat({ leads, initialLeadId, needsLogin }: Props) {
  const validInitial =
    initialLeadId && leads.some((l) => l.id === initialLeadId) ? initialLeadId : null;

  const [activeId, setActiveId] = useState<number | null>(
    validInitial ?? leads[0]?.id ?? null
  );
  const [draft, setDraft] = useState('');

  const effectiveActiveId =
    activeId && leads.some((lead) => lead.id === activeId)
      ? activeId
      : validInitial ?? leads[0]?.id ?? null;

  const activeLead = useMemo(
    () => leads.find((lead) => lead.id === effectiveActiveId) ?? null,
    [leads, effectiveActiveId]
  );
  const messages = activeLead ? getDemoThread(activeLead) : [];

  if (needsLogin) {
    return (
      <div className={styles.pageFill}>
        <div className={`${styles.shell} ${styles.shellSolo} ${motion.build}`}>
          <div className={styles.chatEmpty}>
          <p className={styles.chatEmptyTitle}>Inicia sesión</p>
          <p className={styles.chatEmptyText}>Necesitas entrar con tu usuario de asesor para ver tus chats.</p>
          <Link href="/login" className={styles.chatEmptyLink}>
            Ir al login
          </Link>
        </div>
        </div>
      </div>
    );
  }

  if (leads.length === 0) {
    return (
      <div className={styles.pageFill}>
        <div className={`${styles.shell} ${styles.shellSolo} ${motion.build}`}>
          <div className={styles.chatEmpty}>
          <p className={styles.chatEmptyTitle}>Sin conversaciones aún</p>
          <p className={styles.chatEmptyText}>
            Solo aparecen chats de clientes que tomaste en la bandeja. Ve a Bandeja, pulsa{' '}
            <strong>Tomar cliente</strong> y vuelve aquí.
          </p>
          <Link href="/crm/clientes" className={styles.chatEmptyLink}>
            Ver mis clientes
          </Link>
        </div>
        </div>
      </div>
    );
  }

  return (
    <div className={styles.pageFill}>
      <div className={styles.shell}>
      <div className={styles.sidebar}>
        <div className={`${styles.sidebarHeader} ${motion.animSearch}`}>
          <h2 className={styles.sidebarTitle}>Mis clientes</h2>
          <p className={styles.sidebarHint}>WhatsApp · solo tu cartera</p>
        </div>
        <div className={`${styles.threadList} ${motion.threadCascade}`}>
          {leads.map((lead) => {
            const last = getLastMessageDisplay(lead);
            return (
              <button
                key={lead.id}
                type="button"
                className={`${styles.threadItem} ${lead.id === effectiveActiveId ? styles.threadItemActive : ''}`}
                onClick={() => setActiveId(lead.id)}
              >
                <CrmContactAvatar name={lead.name} phone={lead.phone} size="thread" />
                <div className={styles.threadBody}>
                  <span className={styles.threadName}>{lead.name}</span>
                  <span className={styles.threadPreview}>
                    {last.preview} · {last.whenLabel}
                  </span>
                </div>
                {lead.unread_count > 0 ? <span className={styles.unread}>{lead.unread_count}</span> : null}
              </button>
            );
          })}
        </div>
      </div>

      <div className={styles.chatPane}>
        {activeLead ? (
          <>
            <header className={`${styles.chatHeader} ${motion.animSearch}`}>
              <div className={styles.chatHeaderProfile}>
                <CrmContactAvatar name={activeLead.name} phone={activeLead.phone} size="thread" />
                <div>
                  <h3 className={styles.chatTitle}>{activeLead.name}</h3>
                  <p className={styles.chatSub}>{activeLead.phone}</p>
                </div>
              </div>
              <Link href="/crm/clientes" className={`${styles.backLink} ${motion.animCta}`}>
                Mis clientes
              </Link>
            </header>

            <div key={effectiveActiveId ?? 'none'} className={`${styles.messages} ${motion.bubbleCascade}`}>
              <div className={styles.dayDivider}>Hoy</div>
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`${styles.bubbleRow} ${msg.direction === 'inbound' ? styles.inbound : styles.outbound}`}
                >
                  <div className={styles.bubble}>
                    <p>{msg.text}</p>
                    <span className={styles.bubbleTime}>{msg.time}</span>
                  </div>
                </div>
              ))}
            </div>

            <form
              className={`${styles.composer} ${motion.animCta}`}
              onSubmit={(e) => {
                e.preventDefault();
                setDraft('');
              }}
            >
              <input
                type="text"
                className={styles.composerInput}
                placeholder="Escribe un mensaje..."
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
              />
              <button type="submit" className={`${styles.composerSend} ${motion.animSend}`} aria-label="Enviar">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                  <path d="M2 21l21-9L2 3v7l15 2-15 2v7z" />
                </svg>
              </button>
            </form>
          </>
        ) : (
          <div className={styles.chatEmpty}>Selecciona una conversación</div>
        )}
      </div>
    </div>
    </div>
  );
}
