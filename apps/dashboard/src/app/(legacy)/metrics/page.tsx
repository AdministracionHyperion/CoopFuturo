'use client';
import { useEffect, useState } from 'react';

type DashboardOverview = {
  generatedAt: string;
  metrics: {
    databaseReady: boolean;
    campaignCount: number;
    leadCount: number;
    pendingLeads: number;
    calledLeads: number;
    failedLeads: number;
    messageCount: number;
    outboundMessages: number;
    inboundMessages: number;
    contactRate: number;
    failureRate: number;
    recentMessages: Array<{
      id: number;
      contactName: string;
      phoneRef: string;
      preview: string;
      direction: string;
      status: string;
      createdAt: string;
    }>;
    recentCampaigns: Array<{
      id: number;
      name: string;
      status: string;
      templateName: string;
      leadCount: number;
    }>;
    error?: string;
  };
  elevenLabs: {
    configured: boolean;
    liveCallsEnabled: boolean;
    providerEgressEnabled: boolean;
    canMakeOutboundCalls: boolean;
    agent: {
      name: string;
      language: string | null;
      llm: string | null;
      hasFirstMessage: boolean;
      hasSystemPrompt: boolean;
      toolCount: number;
      knowledgeBaseCount: number;
      workflowPresent: boolean;
      whatsappAccountCount: number;
    } | null;
    agents: unknown[];
    phoneNumbers: unknown[];
    outboundNumbers: unknown[];
    blockers: string[];
    dataCatalog: string[];
    error?: string;
  };
  whatsapp: {
    configured: boolean;
    connected: boolean;
    sendEnabled: boolean;
    source?: string | null;
    displayPhoneNumber?: string;
    verifiedName?: string;
    error?: string;
  };
};

const emptyOverview: DashboardOverview = {
  generatedAt: '',
  metrics: {
    databaseReady: false,
    campaignCount: 0,
    leadCount: 0,
    pendingLeads: 0,
    calledLeads: 0,
    failedLeads: 0,
    messageCount: 0,
    outboundMessages: 0,
    inboundMessages: 0,
    contactRate: 0,
    failureRate: 0,
    recentMessages: [],
    recentCampaigns: [],
  },
  elevenLabs: {
    configured: false,
    liveCallsEnabled: false,
    providerEgressEnabled: false,
    canMakeOutboundCalls: false,
    agent: null,
    agents: [],
    phoneNumbers: [],
    outboundNumbers: [],
    blockers: [],
    dataCatalog: [],
  },
  whatsapp: {
    configured: false,
    connected: false,
    sendEnabled: false,
  },
};

export default function DashboardMetrics() {
  const [overview, setOverview] = useState<DashboardOverview>(emptyOverview);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch('/api/dashboard/overview')
      .then((r) => r.json())
      .then((data: DashboardOverview) => setOverview(data))
      .catch(() => setOverview(emptyOverview))
      .finally(() => setLoading(false));
  }, []);

  const metrics = overview.metrics;
  const agent = overview.elevenLabs.agent;

  return (
    <div>
      <h1 className="text-3xl font-bold mb-2">CRM CoopFuturo</h1>
      <p className="subtitle">KPIs operativos, estado del agente y preparacion de WhatsApp.</p>

      <div className="metrics-grid">
        <MetricCard title="Campanas" value={loading ? '...' : metrics.campaignCount} />
        <MetricCard title="Contactos" value={loading ? '...' : metrics.leadCount} />
        <MetricCard title="Pendientes" value={loading ? '...' : metrics.pendingLeads} />
        <MetricCard title="Llamados" value={loading ? '...' : metrics.calledLeads} />
        <MetricCard title="Mensajes" value={loading ? '...' : metrics.messageCount} />
        <MetricCard title="Contacto" value={loading ? '...' : percent(metrics.contactRate)} />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.5rem', marginBottom: '1.5rem' }}>
        <div className="glass-card">
          <h2 className="card-title">Agente CoopFuturo</h2>
          {overview.elevenLabs.error ? (
            <p style={{ color: '#F59E0B' }}>{overview.elevenLabs.error}</p>
          ) : agent ? (
            <div style={{ display: 'grid', gap: '0.75rem' }}>
              <InfoRow label="Nombre" value={agent.name} />
              <InfoRow label="Idioma" value={agent.language || 'no reportado'} />
              <InfoRow label="Modelo" value={agent.llm || 'no reportado'} />
              <InfoRow label="Primer mensaje" value={agent.hasFirstMessage ? 'configurado' : 'faltante'} />
              <InfoRow label="Prompt base" value={agent.hasSystemPrompt ? 'configurado' : 'faltante'} />
              <InfoRow label="Tools / Knowledge" value={`${agent.toolCount} / ${agent.knowledgeBaseCount}`} />
              <InfoRow label="Workflow" value={agent.workflowPresent ? 'presente' : 'no reportado'} />
            </div>
          ) : (
            <p style={{ color: 'var(--text-secondary)' }}>Agente no configurado o no encontrado.</p>
          )}
        </div>

        <div className="glass-card">
          <h2 className="card-title">Conexiones</h2>
          <div style={{ display: 'grid', gap: '0.75rem' }}>
            <InfoRow label="ElevenLabs" value={overview.elevenLabs.configured ? 'con API key' : 'sin API key'} />
            <InfoRow label="Llamadas reales" value={overview.elevenLabs.canMakeOutboundCalls ? 'habilitadas' : 'bloqueadas'} />
            <InfoRow label="Numeros disponibles" value={String(overview.elevenLabs.phoneNumbers.length)} />
            <InfoRow label="Numeros outbound" value={String(overview.elevenLabs.outboundNumbers.length)} />
            <InfoRow label="WhatsApp config" value={overview.whatsapp.configured ? 'configurado' : 'pendiente'} />
            <InfoRow label="WhatsApp envio" value={overview.whatsapp.sendEnabled ? 'habilitado' : 'bloqueado'} />
          </div>
          {overview.elevenLabs.blockers?.length ? (
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginTop: '1rem' }}>
              Bloqueos: {overview.elevenLabs.blockers.join(', ')}
            </p>
          ) : null}
          {overview.whatsapp.error ? (
            <p style={{ color: '#F59E0B', fontSize: '0.85rem', marginTop: '0.75rem' }}>{overview.whatsapp.error}</p>
          ) : null}
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '1.5rem' }}>
        <div className="glass-card">
          <h2 className="card-title">Actividad reciente</h2>
          {metrics.recentMessages.length === 0 ? (
            <p style={{ color: 'var(--text-secondary)' }}>Sin mensajes registrados todavia.</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {metrics.recentMessages.map((log) => (
                <ActivityRow
                  key={log.id}
                  title={log.contactName}
                  subtitle={log.phoneRef}
                  badge={`${log.direction} / ${log.status}`}
                  detail={new Date(log.createdAt).toLocaleString()}
                />
              ))}
            </div>
          )}
        </div>

        <div className="glass-card">
          <h2 className="card-title">Campanas recientes</h2>
          {metrics.recentCampaigns.length === 0 ? (
            <p style={{ color: 'var(--text-secondary)' }}>Sin campanas creadas todavia.</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {metrics.recentCampaigns.map((campaign) => (
                <ActivityRow
                  key={campaign.id}
                  title={campaign.name}
                  subtitle={campaign.templateName}
                  badge={campaign.status}
                  detail={`${campaign.leadCount} contactos`}
                />
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function MetricCard({ title, value }: { title: string; value: string | number }) {
  return (
    <div className="glass-card metric-card">
      <span className="metric-title">{title}</span>
      <span className="metric-value">{value}</span>
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.5rem' }}>
      <span style={{ color: 'var(--text-secondary)' }}>{label}</span>
      <span style={{ color: '#fff', fontWeight: 600, textAlign: 'right' }}>{value}</span>
    </div>
  );
}

function ActivityRow({ title, subtitle, badge, detail }: { title: string; subtitle: string; badge: string; detail: string }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '1rem', paddingBottom: '1rem', borderBottom: '1px solid var(--border-color)' }}>
      <div style={{ minWidth: 0 }}>
        <p style={{ fontWeight: 500, color: '#fff', overflowWrap: 'anywhere' }}>{title}</p>
        <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>{subtitle}</p>
      </div>
      <div style={{ textAlign: 'right', flexShrink: 0 }}>
        <span
          style={{
            display: 'inline-block',
            padding: '0.25rem 0.75rem',
            borderRadius: '1rem',
            fontSize: '0.75rem',
            fontWeight: 600,
            backgroundColor: 'rgba(79, 70, 229, 0.2)',
            color: 'var(--primary-color)',
          }}
        >
          {badge}
        </span>
        <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>{detail}</p>
      </div>
    </div>
  );
}

function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}
