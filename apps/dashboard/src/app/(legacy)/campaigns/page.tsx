'use client';
import { useCallback, useEffect, useRef, useState } from 'react';

type Campaign = {
  id: number;
  name: string;
  template: { name: string };
  _count: { leads: number };
  status: string;
};

type Template = { id: number; name: string; status: string };

type CoopFuturoAgent = {
  safeId: string;
  name: string;
  language: string | null;
  llm: string | null;
  hasFirstMessage: boolean;
  hasSystemPrompt: boolean;
  toolCount: number;
  knowledgeBaseCount: number;
  workflowPresent: boolean;
};

type CoopFuturoPhoneNumber = {
  safeId: string;
  displayPhoneRef: string;
  label: string;
  provider: string;
  supportsOutbound: boolean;
  assignedAgentName: string | null;
};

type ElevenLabsResources = {
  configured: boolean;
  liveCallsEnabled: boolean;
  providerEgressEnabled: boolean;
  agent: CoopFuturoAgent | null;
  outboundNumbers: CoopFuturoPhoneNumber[];
  canMakeOutboundCalls: boolean;
  blockers: string[];
  error?: string;
};

export default function CampaignsDashboard() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [resources, setResources] = useState<ElevenLabsResources | null>(null);
  const [resourcesLoading, setResourcesLoading] = useState(true);

  const [name, setName] = useState('');
  const [templateId, setTemplateId] = useState('');
  const [file, setFile] = useState<File | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const fetchCampaigns = useCallback(() => {
    fetch('/api/campaigns')
      .then((r) => r.json())
      .then((d) => {
        if (d.campaigns) setCampaigns(d.campaigns);
      });
  }, []);

  useEffect(() => {
    fetchCampaigns();
    fetch('/api/templates')
      .then((r) => r.json())
      .then((d) => {
        if (d.templates) setTemplates(d.templates.filter((t: Template) => t.status === 'APPROVED'));
      });

    fetch('/api/elevenlabs/resources')
      .then((r) => r.json())
      .then((d: ElevenLabsResources) => setResources(d))
      .catch(() =>
        setResources({
          configured: false,
          liveCallsEnabled: false,
          providerEgressEnabled: false,
          agent: null,
          outboundNumbers: [],
          canMakeOutboundCalls: false,
          blockers: ['elevenlabs_unreachable'],
          error: 'No se pudo conectar con ElevenLabs',
        })
      )
      .finally(() => setResourcesLoading(false));
  }, [fetchCampaigns]);

  const agent = resources?.agent || null;
  const phoneNumber = resources?.outboundNumbers?.[0] || null;
  const canCreateCampaign = Boolean(agent && phoneNumber && !resourcesLoading);
  const canStartCampaign = Boolean(resources?.canMakeOutboundCalls);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return alert('Sube un archivo de Excel (.xlsx)');
    if (!canCreateCampaign) return alert('CoopFuturo no tiene agente y numero outbound listos en el servidor.');

    const formData = new FormData();
    formData.append('name', name);
    formData.append('templateId', templateId);
    formData.append('file', file);

    const res = await fetch('/api/campaigns/upload', {
      method: 'POST',
      body: formData,
    });

    const data = await res.json();
    if (res.ok) {
      alert('Campana creada. Las llamadas reales siguen bloqueadas hasta activar los flags de proveedor.');
      setName('');
      setTemplateId('');
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
      fetchCampaigns();
    } else {
      alert(data.error || 'Error al crear campana.');
    }
  };

  const handleStart = async (campaignId: number) => {
    if (!canStartCampaign) {
      alert('Las llamadas reales estan deshabilitadas por configuracion.');
      return;
    }

    if (!confirm('Iniciar campana y llamar a todos los contactos pendientes con el agente CoopFuturo?')) {
      return;
    }

    const res = await fetch(`/api/campaigns/${campaignId}/start`, { method: 'POST' });
    const data = await res.json();

    if (res.ok) {
      const failed = data.results?.filter((r: { status: string }) => r.status === 'FAILED').length || 0;
      if (failed > 0) {
        alert(`Campana procesada: ${data.processed - failed} llamadas exitosas, ${failed} fallidas.`);
      } else {
        alert(`Campana iniciada. ${data.processed} llamadas en cola.`);
      }
      fetchCampaigns();
    } else {
      alert(data.error || 'Error al iniciar campana.');
    }
  };

  return (
    <div>
      <h1 className="text-3xl font-bold mb-2">Campanas CoopFuturo</h1>
      <p className="subtitle">Carga de bases y control outbound con el agente CoopFuturo.</p>

      <div
        className="glass-card"
        style={{
          marginBottom: '1.5rem',
          padding: '1rem',
          borderColor: canCreateCampaign ? 'rgba(16,185,129,0.4)' : 'rgba(245,158,11,0.4)',
        }}
      >
        <h3 style={{ color: '#fff', fontWeight: 600, marginBottom: '0.5rem' }}>Estado ElevenLabs</h3>
        {resourcesLoading ? (
          <p style={{ color: 'var(--text-secondary)' }}>Verificando configuracion...</p>
        ) : resources?.error ? (
          <p style={{ color: '#F59E0B' }}>{resources.error}</p>
        ) : agent && phoneNumber ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.75rem' }}>
            <StatusBlock title="Agente" value={agent.name} detail={`${agent.language || 'es'} / ${agent.llm || 'LLM no reportado'}`} />
            <StatusBlock title="Numero outbound" value={phoneNumber.displayPhoneRef} detail={`${phoneNumber.label} / ${phoneNumber.provider}`} />
            <StatusBlock
              title="Llamadas reales"
              value={canStartCampaign ? 'habilitadas' : 'bloqueadas'}
              detail={resources?.blockers?.join(', ') || 'sin bloqueos'}
            />
            <StatusBlock
              title="Prompt"
              value={agent.hasSystemPrompt ? 'configurado' : 'sin prompt'}
              detail={`tools: ${agent.toolCount} / knowledge: ${agent.knowledgeBaseCount}`}
            />
          </div>
        ) : (
          <p style={{ color: '#F59E0B' }}>Falta configurar agente o numero outbound en variables del servidor.</p>
        )}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(320px, 0.85fr) minmax(360px, 1.15fr)', gap: '2rem' }}>
        <div className="glass-card">
          <h2 style={{ fontSize: '1.25rem', fontWeight: 600, marginBottom: '1rem', color: '#fff' }}>
            Crear campana
          </h2>
          <form onSubmit={handleCreate} className="form-stack">
            <div className="form-group">
              <label className="form-label">Nombre de la campana</label>
              <input
                type="text"
                className="form-input"
                placeholder="Ej: Reactivacion Julio 2026"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label">Plantilla de WhatsApp aprobada</label>
              <select
                className="form-select"
                value={templateId}
                onChange={(e) => setTemplateId(e.target.value)}
                required
              >
                <option value="" disabled>
                  Selecciona una plantilla...
                </option>
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Base de datos</label>
              <p className="form-hint">El archivo debe tener columnas: Nombre y Telefono.</p>
              <input
                type="file"
                className="form-file"
                accept=".xlsx, .xls, .csv"
                ref={fileInputRef}
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                required
              />
            </div>

            <button type="submit" className="btn btn-primary" style={{ alignSelf: 'flex-start' }} disabled={!canCreateCampaign}>
              Crear campana
            </button>
          </form>
        </div>

        <div className="glass-card">
          <h2 style={{ fontSize: '1.25rem', fontWeight: 600, marginBottom: '1rem', color: '#fff' }}>
            Historial de campanas
          </h2>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {campaigns.length === 0 ? (
              <p style={{ color: 'var(--text-secondary)' }}>No hay campanas creadas.</p>
            ) : null}
            {campaigns.map((c) => (
              <div
                key={c.id}
                style={{
                  padding: '1rem',
                  border: '1px solid var(--border-color)',
                  borderRadius: '0.5rem',
                  background: 'rgba(255,255,255,0.05)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem', gap: '1rem' }}>
                  <span style={{ fontWeight: 600, color: '#fff' }}>{c.name}</span>
                  <span
                    style={{
                      fontSize: '0.75rem',
                      padding: '0.2rem 0.5rem',
                      borderRadius: '1rem',
                      background: c.status === 'RUNNING' ? 'rgba(16,185,129,0.2)' : 'rgba(79,70,229,0.2)',
                      color: c.status === 'RUNNING' ? 'var(--accent-color)' : 'var(--primary-color)',
                      whiteSpace: 'nowrap',
                    }}
                  >
                    {c.status}
                  </span>
                </div>
                <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>Plantilla: {c.template?.name}</p>
                <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>Contactos cargados: {c._count.leads}</p>
                {c.status === 'DRAFT' && (
                  <button
                    type="button"
                    className="btn btn-primary"
                    style={{ marginTop: '0.75rem', fontSize: '0.875rem', padding: '0.4rem 1rem' }}
                    onClick={() => handleStart(c.id)}
                    disabled={!canStartCampaign}
                    title={canStartCampaign ? 'Iniciar llamadas reales' : 'Llamadas reales deshabilitadas'}
                  >
                    Iniciar campana
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function StatusBlock({ title, value, detail }: { title: string; value: string; detail: string }) {
  return (
    <div style={{ padding: '0.75rem', background: 'rgba(0,0,0,0.2)', borderRadius: '0.375rem' }}>
      <p style={{ color: 'var(--text-secondary)', fontSize: '0.75rem', marginBottom: '0.25rem' }}>{title}</p>
      <p style={{ color: '#fff', fontWeight: 600 }}>{value}</p>
      <p style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', marginTop: '0.25rem' }}>{detail}</p>
    </div>
  );
}
