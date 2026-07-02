'use client';
import { useEffect, useState } from 'react';

type SafeWhatsAppConfig = {
  phoneNumberId?: string;
  businessAccountId?: string;
  accessTokenConfigured?: boolean;
  verifyTokenConfigured?: boolean;
};

export default function SettingsDashboard() {
  const [accessToken, setAccessToken] = useState('');
  const [phoneNumberId, setPhoneNumberId] = useState('');
  const [businessAccountId, setBusinessAccountId] = useState('');
  const [verifyToken, setVerifyToken] = useState('');
  const [accessTokenConfigured, setAccessTokenConfigured] = useState(false);
  const [verifyTokenConfigured, setVerifyTokenConfigured] = useState(false);

  useEffect(() => {
    fetch('/api/settings')
      .then((res) => res.json())
      .then((data: { config?: SafeWhatsAppConfig }) => {
        if (data.config) {
          setPhoneNumberId(data.config.phoneNumberId || '');
          setBusinessAccountId(data.config.businessAccountId || '');
          setAccessTokenConfigured(Boolean(data.config.accessTokenConfigured));
          setVerifyTokenConfigured(Boolean(data.config.verifyTokenConfigured));
        }
      });
  }, []);

  const webhookUrl = '/api/webhooks/whatsapp';

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await fetch('/api/settings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ accessToken, phoneNumberId, businessAccountId, verifyToken }),
      });
      const data = await res.json();
      if (res.ok) {
        setAccessToken('');
        setVerifyToken('');
        setAccessTokenConfigured(Boolean(data.config?.accessTokenConfigured));
        setVerifyTokenConfigured(Boolean(data.config?.verifyTokenConfigured));
        alert('Configuracion guardada.');
      } else {
        alert(data.error || 'Error al guardar configuracion.');
      }
    } catch (error) {
      console.error(error);
      alert('Error de red al guardar.');
    }
  };

  return (
    <div>
      <h1 className="text-3xl font-bold mb-2">Configuracion Meta Oficial</h1>
      <p className="subtitle">Conexion preparada para WhatsApp Business. El envio real depende de WHATSAPP_SEND_ENABLED.</p>

      <div className="glass-card" style={{ maxWidth: '760px' }}>
        <form onSubmit={handleSave} className="form-stack">
          <div className="form-group">
            <label className="form-label">System User Access Token</label>
            <input
              type="password"
              className="form-input"
              placeholder={accessTokenConfigured ? 'Token guardado. Dejar vacio para conservarlo.' : 'Pegar token de Meta'}
              value={accessToken}
              onChange={(e) => setAccessToken(e.target.value)}
            />
            <p className="form-hint">
              Estado: {accessTokenConfigured ? 'token configurado' : 'sin token guardado'}.
            </p>
          </div>

          <div className="form-group">
            <label className="form-label">Phone Number ID</label>
            <input
              type="text"
              className="form-input"
              placeholder="Identificador del numero de telefono"
              value={phoneNumberId}
              onChange={(e) => setPhoneNumberId(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label">WhatsApp Business Account ID</label>
            <input
              type="text"
              className="form-input"
              placeholder="Identificador de la cuenta WABA"
              value={businessAccountId}
              onChange={(e) => setBusinessAccountId(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Webhook Verify Token</label>
            <input
              type="password"
              className="form-input"
              placeholder={verifyTokenConfigured ? 'Token guardado. Dejar vacio para conservarlo.' : 'Definir token de verificacion'}
              value={verifyToken}
              onChange={(e) => setVerifyToken(e.target.value)}
            />
            <p className="form-hint">
              Estado: {verifyTokenConfigured ? 'verify token configurado' : 'sin verify token guardado'}.
            </p>
          </div>

          <div
            style={{
              marginTop: '1rem',
              padding: '1rem',
              background: 'rgba(79, 70, 229, 0.1)',
              borderRadius: '0.5rem',
              border: '1px solid rgba(79, 70, 229, 0.3)',
            }}
          >
            <h4 style={{ color: '#fff', marginBottom: '0.5rem' }}>Webhook URL para Meta</h4>
            <code
              style={{
                background: 'rgba(0,0,0,0.5)',
                padding: '0.5rem',
                borderRadius: '0.25rem',
                display: 'block',
                color: 'var(--accent-color)',
                overflowWrap: 'anywhere',
              }}
            >
              {webhookUrl}
            </code>
          </div>

          <button type="submit" className="btn btn-primary" style={{ alignSelf: 'flex-start' }}>
            Guardar configuracion
          </button>
        </form>
      </div>
    </div>
  );
}
