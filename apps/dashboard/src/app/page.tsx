import Image from "next/image";

type Kpi = {
  label: string;
  value: string;
  detail: string;
  tone: "green" | "blue" | "amber" | "neutral";
};

type FunnelStage = {
  label: string;
  value: string;
  percent: number;
  caption: string;
};

type Lead = {
  name: string;
  phone: string;
  flow: "A" | "B";
  status: string;
  university: string;
  amount: string;
  lastMessage: string;
  priority: "Alta" | "Media";
};

type Advisor = {
  name: string;
  initials: string;
  active: number;
  firstReply: string;
  closeRate: string;
};

const kpis: Kpi[] = [
  {
    label: "Base segmentada",
    value: "31.000",
    detail: "Flujo A continuacion + Flujo B reactivacion",
    tone: "blue"
  },
  {
    label: "Intencion positiva",
    value: "17,8%",
    detail: "Leads que aceptan seguir por WhatsApp",
    tone: "green"
  },
  {
    label: "WhatsApp reservado",
    value: "312",
    detail: "Mensajes enviados solo a interesados",
    tone: "amber"
  },
  {
    label: "Leads a asesor",
    value: "86",
    detail: "Calientes para cierre humano",
    tone: "neutral"
  }
];

const funnel: FunnelStage[] = [
  {
    label: "Base cargada",
    value: "31.000",
    percent: 100,
    caption: "Contactos con flujo, telefono y consentimiento"
  },
  {
    label: "Llamadas Valerie",
    value: "1.870",
    percent: 62,
    caption: "Filtro telefonico antes de tocar WhatsApp"
  },
  {
    label: "Interesados",
    value: "312",
    percent: 38,
    caption: "Webhook post-call con quiere_continuar=true"
  },
  {
    label: "Respondieron",
    value: "147",
    percent: 25,
    caption: "Ventana de servicio abierta"
  },
  {
    label: "En gestion",
    value: "86",
    percent: 18,
    caption: "Asignados a asesores para cierre"
  }
];

const leads: Lead[] = [
  {
    name: "Camila Rios",
    phone: "***2184",
    flow: "A",
    status: "Caliente",
    university: "Universidad Industrial de Santander",
    amount: "$8.400.000",
    lastMessage: "Si, envio el recibo esta tarde.",
    priority: "Alta"
  },
  {
    name: "Andres Mejia",
    phone: "***7741",
    flow: "A",
    status: "Respondio",
    university: "UNAB",
    amount: "$6.900.000",
    lastMessage: "Necesito confirmar la fecha limite.",
    priority: "Alta"
  },
  {
    name: "Laura Gomez",
    phone: "***9026",
    flow: "B",
    status: "Interesada",
    university: "Posgrado por definir",
    amount: "$11.200.000",
    lastMessage: "Quiero retomar, pero debo revisar cuotas.",
    priority: "Media"
  }
];

const advisors: Advisor[] = [
  {
    name: "Asesor 01",
    initials: "A1",
    active: 18,
    firstReply: "02:14",
    closeRate: "31%"
  },
  {
    name: "Asesor 02",
    initials: "A2",
    active: 14,
    firstReply: "03:05",
    closeRate: "27%"
  },
  {
    name: "Asesor 03",
    initials: "A3",
    active: 21,
    firstReply: "01:48",
    closeRate: "34%"
  }
];

const demoSteps = [
  "Valerie llama al asociado con flujo A o B",
  "El webhook llega con lead_id y quiere_continuar",
  "WhatsApp se dispara solo al lead interesado",
  "El lead entra caliente a la bandeja",
  "El asesor toma el caso y registra resultado"
];

export default function Home() {
  return (
    <main className="app-shell">
      <aside className="sidebar" aria-label="Navegacion principal">
        <div className="brand-lockup">
          <Image
            src="/brand/logocoopfuturo.jpg"
            alt="CoopFuturo"
            width={42}
            height={42}
            className="brand-logo"
            priority
          />
          <div>
            <div className="brand-name">CoopFuturo</div>
            <div className="brand-subtitle">PULSO CRM</div>
          </div>
        </div>

        <nav className="nav-list">
          <a className="nav-item active" href="#embudo">
            Embudo
          </a>
          <a className="nav-item" href="#crm">
            CRM asesores
          </a>
          <a className="nav-item" href="#whatsapp">
            WhatsApp
          </a>
          <a className="nav-item" href="#economia">
            ROI
          </a>
        </nav>

        <div className="sidebar-summary">
          <span className="live-dot" />
          Piloto controlado
        </div>
      </aside>

      <section className="workspace">
        <header className="hero">
          <div className="hero-copy">
            <p className="eyebrow">Motor de conversion conversacional</p>
            <h1>PULSO filtra por llamada y entrega a los asesores solo leads calientes.</h1>
            <p className="hero-lead">
              Vista de piloto para mostrar llamada IA, WhatsApp, CRM y embudo sin
              reemplazar la arquitectura segura de main.
            </p>
          </div>
          <div className="hero-panel" aria-label="Estado del piloto">
            <div className="hero-panel-label">Demo end-to-end</div>
            <div className="hero-panel-value">1 / 1 / 1 / 1</div>
            <div className="hero-panel-detail">llamada, interes, WhatsApp y asesor</div>
          </div>
        </header>

        <section className="kpi-grid" aria-label="Indicadores principales">
          {kpis.map((kpi) => (
            <article className={`kpi-card ${kpi.tone}`} key={kpi.label}>
              <span>{kpi.label}</span>
              <strong>{kpi.value}</strong>
              <small>{kpi.detail}</small>
            </article>
          ))}
        </section>

        <section className="dashboard-grid">
          <article className="panel funnel-panel" id="embudo">
            <div className="section-heading">
              <p className="eyebrow">Embudo en vivo</p>
              <h2>De base pasiva a cierre humano</h2>
            </div>

            <div className="funnel-list">
              {funnel.map((stage) => (
                <div className="funnel-row" key={stage.label}>
                  <div className="funnel-meta">
                    <strong>{stage.label}</strong>
                    <span>{stage.caption}</span>
                  </div>
                  <div className="funnel-track" aria-hidden>
                    <span style={{ width: `${stage.percent}%` }} />
                  </div>
                  <div className="funnel-value">{stage.value}</div>
                </div>
              ))}
            </div>
          </article>

          <article className="panel demo-panel">
            <div className="section-heading">
              <p className="eyebrow">Cadena del demo</p>
              <h2>Orden exacto de la presentacion</h2>
            </div>
            <ol className="step-list">
              {demoSteps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
          </article>
        </section>

        <section className="crm-grid" id="crm">
          <article className="panel lead-panel">
            <div className="section-heading compact">
              <p className="eyebrow">Bandeja CRM</p>
              <h2>Leads listos para asesor</h2>
            </div>

            <div className="lead-list">
              {leads.map((lead) => (
                <div className="lead-row" key={lead.phone}>
                  <div className="avatar" aria-hidden>
                    {lead.name
                      .split(" ")
                      .slice(0, 2)
                      .map((part) => part[0])
                      .join("")}
                  </div>
                  <div className="lead-main">
                    <div className="lead-title">
                      <strong>{lead.name}</strong>
                      <span className={`priority ${lead.priority.toLowerCase()}`}>
                        {lead.priority}
                      </span>
                    </div>
                    <div className="lead-detail">
                      Flujo {lead.flow} - {lead.phone} - {lead.amount}
                    </div>
                    <p>{lead.lastMessage}</p>
                  </div>
                  <span className="status-badge">{lead.status}</span>
                </div>
              ))}
            </div>
          </article>

          <article className="panel conversation-panel">
            <div className="section-heading compact">
              <p className="eyebrow">Conversacion WhatsApp</p>
              <h2>Handoff asesor</h2>
            </div>

            <div className="chat-window">
              <div className="message inbound">
                Ya respondi la llamada. Me interesa continuar con el cupo.
              </div>
              <div className="message outbound">
                Perfecto, Camila. Enviame el recibo de matricula y te acompano
                con el siguiente paso.
              </div>
              <div className="attachment">recibo_matricula.pdf recibido</div>
            </div>
          </article>
        </section>

        <section className="bottom-grid">
          <article className="panel" id="whatsapp">
            <div className="section-heading compact">
              <p className="eyebrow">Capacidad WhatsApp</p>
              <h2>Mensajes reservados para interesados</h2>
            </div>
            <div className="capacity-meter">
              <span style={{ width: "31%" }} />
            </div>
            <div className="capacity-label">
              <strong>31%</strong>
              <span>del cupo diario usado en el piloto</span>
            </div>
          </article>

          <article className="panel" id="economia">
            <div className="section-heading compact">
              <p className="eyebrow">Equipo comercial</p>
              <h2>Asesores activos</h2>
            </div>
            <div className="advisor-list">
              {advisors.map((advisor) => (
                <div className="advisor-row" key={advisor.name}>
                  <div className="avatar small" aria-hidden>
                    {advisor.initials}
                  </div>
                  <strong>{advisor.name}</strong>
                  <span>{advisor.active} casos</span>
                  <span>{advisor.firstReply} min</span>
                  <span>{advisor.closeRate}</span>
                </div>
              ))}
            </div>
          </article>
        </section>
      </section>
    </main>
  );
}
