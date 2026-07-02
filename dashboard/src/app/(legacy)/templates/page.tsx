'use client';
import { useCallback, useEffect, useState } from 'react';

type Template = {
  id: number;
  name: string;
  content: string;
  language: string;
  status: string;
};

export default function TemplatesDashboard() {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [name, setName] = useState('');
  const [content, setContent] = useState('');
  const [language, setLanguage] = useState('es');

  const fetchTemplates = useCallback(() => {
    fetch('/api/templates')
      .then(res => res.json())
      .then(data => {
        if (data.templates) setTemplates(data.templates);
      });
  }, []);

  useEffect(() => {
    fetchTemplates();
  }, [fetchTemplates]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await fetch('/api/templates', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, content, language })
    });
    
    if (res.ok) {
      alert('Plantilla creada. Recuerda que en producción debe ser aprobada por Meta.');
      setName('');
      setContent('');
      fetchTemplates();
    }
  };

  return (
    <div>
      <h1 className="text-3xl font-bold mb-2">Plantillas de WhatsApp</h1>
      <p className="subtitle">Administra las plantillas para envíos iniciales o masivos</p>
      
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2rem' }}>
        <div className="glass-card">
          <h2 style={{ fontSize: '1.25rem', fontWeight: 600, marginBottom: '1rem', color: '#fff' }}>Crear Nueva Plantilla</h2>
          <form onSubmit={handleCreate} className="form-stack">
            <div className="form-group">
              <label className="form-label">Nombre de la Plantilla</label>
              <input
                type="text"
                className="form-input"
                placeholder="ej: info_credito_preaprobado"
                value={name}
                onChange={e => setName(e.target.value.toLowerCase().replace(/ /g, '_'))}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label">Idioma</label>
              <select
                className="form-select"
                value={language}
                onChange={e => setLanguage(e.target.value)}
              >
                <option value="es">Español (es)</option>
                <option value="es_CO">Español Colombia (es_CO)</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Cuerpo del Mensaje</label>
              <p className="form-hint">Usa {'{{1}}'}, {'{{2}}'} para variables (ej. nombre, universidad).</p>
              <textarea
                className="form-textarea"
                rows={5}
                placeholder="Hola {{1}}, te contactamos de CoopFuturo..."
                value={content}
                onChange={e => setContent(e.target.value)}
                required
              />
            </div>

            <button type="submit" className="btn btn-primary" style={{ alignSelf: 'flex-start' }}>Guardar Plantilla</button>
          </form>
        </div>

        <div className="glass-card">
          <h2 style={{ fontSize: '1.25rem', fontWeight: 600, marginBottom: '1rem', color: '#fff' }}>Plantillas Existentes</h2>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {templates.length === 0 ? <p style={{ color: 'var(--text-secondary)' }}>No hay plantillas creadas.</p> : null}
            {templates.map(t => (
              <div key={t.id} style={{ padding: '1rem', border: '1px solid var(--border-color)', borderRadius: '0.5rem', background: 'rgba(255,255,255,0.05)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                  <span style={{ fontWeight: 600, color: '#fff' }}>{t.name}</span>
                  <span style={{ fontSize: '0.75rem', padding: '0.2rem 0.5rem', borderRadius: '1rem', background: t.status === 'APPROVED' ? 'rgba(16,185,129,0.2)' : 'rgba(245,158,11,0.2)', color: t.status === 'APPROVED' ? 'var(--accent-color)' : '#F59E0B' }}>{t.status}</span>
                </div>
                <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', whiteSpace: 'pre-wrap' }}>{t.content}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
