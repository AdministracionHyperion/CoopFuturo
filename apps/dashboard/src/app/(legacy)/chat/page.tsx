'use client';
import { useState, useEffect, useCallback } from 'react';

type Conversation = {
  phone: string;
  name: string;
  lastMsg: string;
  unread: number;
};

type ChatMessage = {
  id: number;
  text: string;
  direction: string;
  createdAt: string;
};

export default function ChatDashboard() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activePhone, setActivePhone] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeName, setActiveName] = useState('');
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(true);

  const fetchConversations = useCallback(async () => {
    try {
      const res = await fetch('/api/chat');
      const data = await res.json();
      if (data.conversations) {
        setConversations(data.conversations);
        if (!activePhone && data.conversations.length > 0) {
          setActivePhone(data.conversations[0].phone);
          setActiveName(data.conversations[0].name);
        }
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [activePhone]);

  const fetchMessages = useCallback(async (phone: string) => {
    try {
      const res = await fetch(`/api/chat?phone=${encodeURIComponent(phone)}`);
      const data = await res.json();
      if (data.messages) setMessages(data.messages);
      if (data.name) setActiveName(data.name);
    } catch (err) {
      console.error(err);
    }
  }, []);

  useEffect(() => {
    const initial = window.setTimeout(() => {
      void fetchConversations();
    }, 0);
    const interval = setInterval(fetchConversations, 5000);
    return () => {
      clearTimeout(initial);
      clearInterval(interval);
    };
  }, [fetchConversations]);

  useEffect(() => {
    if (activePhone) {
      const initial = window.setTimeout(() => {
        void fetchMessages(activePhone);
      }, 0);
      const interval = setInterval(() => fetchMessages(activePhone), 5000);
      return () => {
        clearTimeout(initial);
        clearInterval(interval);
      };
    }
    return undefined;
  }, [activePhone, fetchMessages]);

  const handleSelectChat = (chat: Conversation) => {
    setActivePhone(chat.phone);
    setActiveName(chat.name);
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || !activePhone || sending) return;

    setSending(true);
    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ phone: activePhone, text: input }),
      });
      const data = await res.json();
      if (res.ok) {
        setInput('');
        await fetchMessages(activePhone);
        await fetchConversations();
      } else {
        alert(data.error || 'Error al enviar mensaje');
      }
    } catch {
      alert('Error de red al enviar mensaje');
    } finally {
      setSending(false);
    }
  };

  const formatTime = (dateStr: string) =>
    new Date(dateStr).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  return (
    <div>
      <h1 className="text-3xl font-bold mb-2">Chat de WhatsApp</h1>
      <p className="subtitle">Gestiona las respuestas de los clientes contactados</p>

      <div className="glass-card p-0 overflow-hidden">
        <div className="chat-container">
          <div className="chat-list border-r border-[var(--border-color)] p-4">
            <h3 style={{ color: '#fff', marginBottom: '1rem', fontWeight: 600 }}>Conversaciones</h3>
            {loading && conversations.length === 0 ? (
              <p style={{ color: 'var(--text-secondary)' }}>Cargando...</p>
            ) : conversations.length === 0 ? (
              <p style={{ color: 'var(--text-secondary)' }}>
                No hay conversaciones. Los mensajes entrantes aparecerán aquí vía webhook de Meta.
              </p>
            ) : (
              conversations.map((chat) => (
                <div
                  key={chat.phone}
                  className={`chat-item ${activePhone === chat.phone ? 'active' : ''}`}
                  onClick={() => handleSelectChat(chat)}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <h4>{chat.name}</h4>
                    {chat.unread > 0 && (
                      <span
                        style={{
                          background: 'var(--primary-color)',
                          color: '#fff',
                          borderRadius: '50%',
                          width: '20px',
                          height: '20px',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontSize: '0.75rem',
                        }}
                      >
                        {chat.unread}
                      </span>
                    )}
                  </div>
                  <p>{chat.phone}</p>
                  <p style={{ marginTop: '0.25rem' }}>{chat.lastMsg}</p>
                </div>
              ))
            )}
          </div>

          <div className="chat-window">
            {activePhone ? (
              <>
                <div className="chat-header">
                  <h3 style={{ color: '#fff', fontWeight: 600 }}>{activeName}</h3>
                  <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem' }}>{activePhone}</p>
                </div>

                <div className="chat-messages">
                  {messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`message ${msg.direction === 'INBOUND' ? 'received' : 'sent'}`}
                    >
                      <p>{msg.text}</p>
                      <span
                        style={{
                          fontSize: '0.7rem',
                          opacity: 0.7,
                          display: 'block',
                          textAlign: 'right',
                          marginTop: '0.25rem',
                        }}
                      >
                        {formatTime(msg.createdAt)}
                      </span>
                    </div>
                  ))}
                </div>

                <form className="chat-input" onSubmit={handleSend}>
                  <input
                    type="text"
                    placeholder="Escribe un mensaje para enviar por WhatsApp..."
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    disabled={sending}
                  />
                  <button type="submit" className="btn btn-primary" disabled={sending}>
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <line x1="22" y1="2" x2="11" y2="13" />
                      <polygon points="22 2 15 22 11 13 2 9 22 2" />
                    </svg>
                    {sending ? 'Enviando...' : 'Enviar'}
                  </button>
                </form>
              </>
            ) : (
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  height: '100%',
                  color: 'var(--text-secondary)',
                }}
              >
                Selecciona una conversación
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
