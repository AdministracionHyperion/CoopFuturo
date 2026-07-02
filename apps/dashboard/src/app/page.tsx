const kpis = [
  ["Leads cargados", "0", "Pendiente de conectar Postgres"],
  ["Listos para llamar", "0", "Preflight sin provider egress"],
  ["Aceptan WhatsApp", "0", "Solo post-call true"],
  ["Handoffs", "0", "Webhook o RPA temporal"]
];

const pipeline = [
  ["Carga CRM", "CSV o API con lead_id, telefono, flujo y metadata", "safe"],
  ["Preflight", "Valida datos, consentimiento y ventanas sin llamar", "safe"],
  ["Dialer", "Cola y DDI/ASR; llamadas reales bloqueadas por flags", "blocked"],
  ["Post-call", "Webhook firmado normaliza resultado y actualiza lead", "safe"],
  ["WhatsApp", "Webhook externo primero; RPA aislado solo para demo", "blocked"]
];

export default function Home() {
  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand">CoopFuturo</div>
        <nav className="nav" aria-label="Principal">
          <span>Operacion</span>
          <span>Campanas</span>
          <span>Leads</span>
          <span>WhatsApp</span>
          <span>Auditoria</span>
          <span>Configuracion</span>
        </nav>
      </aside>
      <section className="main">
        <div className="topbar">
          <div>
            <div className="eyebrow">PULSO CRM + Dialer</div>
            <h1>Control operativo para llamadas Valerie A/B y handoff WhatsApp</h1>
          </div>
          <div className="status">Modo seguro por defecto</div>
        </div>

        <section className="grid kpis" aria-label="KPIs">
          {kpis.map(([label, value, help]) => (
            <article className="card" key={label}>
              <div className="muted">{label}</div>
              <div className="metric">{value}</div>
              <div className="muted">{help}</div>
            </article>
          ))}
        </section>

        <section className="grid two-col">
          <article className="card">
            <h2>Flujo end-to-end</h2>
            <div className="pipeline">
              {pipeline.map(([title, detail, state], index) => (
                <div className="step" key={title}>
                  <span className="dot">{index + 1}</span>
                  <span>
                    <strong>{title}</strong>
                    <br />
                    <span className="muted">{detail}</span>
                  </span>
                  <span className={`pill ${state}`}>{state === "safe" ? "listo" : "bloqueado"}</span>
                </div>
              ))}
            </div>
          </article>

          <article className="card">
            <h2>Endpoints base</h2>
            <ul className="api-list">
              <li>
                <code>GET /api/health</code>
                <span>estado</span>
              </li>
              <li>
                <code>POST /api/campaigns/upload</code>
                <span>carga</span>
              </li>
              <li>
                <code>POST /api/campaigns/:id/preflight</code>
                <span>dry-run</span>
              </li>
              <li>
                <code>POST /api/webhooks/elevenlabs</code>
                <span>post-call</span>
              </li>
              <li>
                <code>POST /api/whatsapp/handoff</code>
                <span>handoff</span>
              </li>
            </ul>
          </article>
        </section>
      </section>
    </main>
  );
}
