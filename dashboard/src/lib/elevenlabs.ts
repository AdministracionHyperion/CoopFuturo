import { createHash } from 'node:crypto';

const ELEVENLABS_API = 'https://api.elevenlabs.io/v1';

export type ElevenLabsAgent = {
  agent_id: string;
  name: string;
  archived?: boolean;
  conversation_config?: Record<string, unknown>;
  metadata?: Record<string, unknown>;
  platform_settings?: Record<string, unknown>;
  phone_numbers?: unknown[];
  whatsapp_accounts?: unknown[];
  workflow?: unknown;
  access_info?: unknown;
  tags?: string[];
  version_id?: string;
  branch_id?: string;
  main_branch_id?: string;
  procedures?: unknown[];
  trust_context?: unknown;
};

export type ElevenLabsPhoneNumber = {
  phone_number_id: string;
  phone_number: string;
  label: string;
  provider: string;
  supports_inbound: boolean;
  supports_outbound: boolean;
  assigned_agent?: {
    agent_id: string;
    agent_name: string;
  } | null;
};

export type SafeElevenLabsAgent = {
  id: string;
  safeId: string;
  name: string;
  archived: boolean;
  language: string | null;
  llm: string | null;
  hasFirstMessage: boolean;
  hasSystemPrompt: boolean;
  toolNames: string[];
  toolCount: number;
  knowledgeBaseCount: number;
  phoneNumberCount: number;
  whatsappAccountCount: number;
  workflowPresent: boolean;
  topLevelFields: string[];
  conversationConfigFields: string[];
  promptFields: string[];
};

export type SafeElevenLabsPhoneNumber = {
  id: string;
  safeId: string;
  label: string;
  provider: string;
  supportsInbound: boolean;
  supportsOutbound: boolean;
  assignedAgentName: string | null;
  assignedAgentSafeId: string | null;
  displayPhoneRef: string;
};

export function getConfiguredCoopFuturoAgentId(): string | null {
  return process.env.ELEVENLABS_AGENT_ID?.trim() || null;
}

export function getConfiguredCoopFuturoPhoneNumberId(): string | null {
  return process.env.ELEVENLABS_PHONE_NUMBER_ID?.trim() || null;
}

export function isElevenLabsConfigured(): boolean {
  return Boolean(process.env.ELEVENLABS_API_KEY?.trim());
}

export function isElevenLabsLiveCallsEnabled(): boolean {
  return (
    process.env.ELEVENLABS_PROVIDER_EGRESS_ENABLED === 'true' &&
    process.env.ELEVENLABS_LIVE_CALLS_ENABLED === 'true'
  );
}

function getApiKey(): string {
  const apiKey = process.env.ELEVENLABS_API_KEY;
  if (!apiKey) {
    throw new Error('ELEVENLABS_API_KEY no configurada en .env');
  }
  return apiKey;
}

async function elevenLabsFetch(path: string, options: RequestInit = {}) {
  const response = await fetch(`${ELEVENLABS_API}${path}`, {
    ...options,
    headers: {
      'xi-api-key': getApiKey(),
      'Content-Type': 'application/json',
      ...options.headers,
    },
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail =
      typeof data.detail === 'string'
        ? data.detail
        : data.detail?.message || data.message || 'Error en API de ElevenLabs';
    throw new Error(detail);
  }
  return data;
}

export async function listAgents(): Promise<ElevenLabsAgent[]> {
  if (!isElevenLabsConfigured()) return [];

  const agents: ElevenLabsAgent[] = [];
  let cursor: string | undefined;
  let hasMore = true;
  let pages = 0;

  while (hasMore && pages < 100) {
    pages += 1;
    const query = new URLSearchParams({ page_size: '100' });
    if (cursor) query.set('cursor', cursor);
    const data = await elevenLabsFetch(`/convai/agents?${query.toString()}`);
    agents.push(...((data.agents || []) as ElevenLabsAgent[]));
    hasMore = Boolean(data.has_more);
    cursor = data.next_cursor;
    if (hasMore && !cursor) break;
  }

  return agents.filter((a) => !a.archived);
}

export async function getAgentDetail(agentId: string): Promise<ElevenLabsAgent | null> {
  if (!isElevenLabsConfigured() || !agentId) return null;
  return elevenLabsFetch(`/convai/agents/${encodeURIComponent(agentId)}`);
}

export async function listPhoneNumbers(): Promise<ElevenLabsPhoneNumber[]> {
  if (!isElevenLabsConfigured()) return [];
  const data = await elevenLabsFetch('/convai/phone-numbers');
  if (Array.isArray(data)) return data as ElevenLabsPhoneNumber[];
  return (data.phone_numbers || []) as ElevenLabsPhoneNumber[];
}

export async function getCoopFuturoAgent(): Promise<ElevenLabsAgent | null> {
  const configuredId = getConfiguredCoopFuturoAgentId();
  if (configuredId) {
    const detail = await getAgentDetail(configuredId);
    if (detail) return detail;
  }

  const agents = await listAgents();
  return agents.find((a) => a.name.toLowerCase().includes('coopfuturo')) || null;
}

export async function getPhoneNumberById(
  phoneNumberId: string
): Promise<ElevenLabsPhoneNumber | null> {
  const numbers = await listPhoneNumbers();
  return numbers.find((n) => n.phone_number_id === phoneNumberId) || null;
}

export async function getCoopFuturoPhoneNumbers(): Promise<ElevenLabsPhoneNumber[]> {
  const configuredAgentId = getConfiguredCoopFuturoAgentId();
  const configuredPhoneId = getConfiguredCoopFuturoPhoneNumberId();
  const numbers = await listPhoneNumbers();

  return numbers.filter((n) => {
    if (!n.supports_outbound) return false;
    if (configuredPhoneId && n.phone_number_id === configuredPhoneId) return true;
    return configuredAgentId && n.assigned_agent?.agent_id === configuredAgentId;
  });
}

export async function getCoopFuturoResources() {
  const configured = isElevenLabsConfigured();
  const configuredAgentId = getConfiguredCoopFuturoAgentId();
  const configuredPhoneNumberId = getConfiguredCoopFuturoPhoneNumberId();

  if (!configured) {
    return {
      configured: false,
      error: 'ELEVENLABS_API_KEY no configurada en .env',
      liveCallsEnabled: false,
      providerEgressEnabled: false,
      configuredAgent: Boolean(configuredAgentId),
      configuredPhoneNumber: Boolean(configuredPhoneNumberId),
      agent: null,
      agents: [],
      phoneNumbers: [],
      outboundNumbers: [],
      canMakeOutboundCalls: false,
      blockers: ['elevenlabs_api_key_missing'],
    };
  }

  const [agents, phoneNumbers, agent] = await Promise.all([
    listAgents(),
    listPhoneNumbers(),
    getCoopFuturoAgent(),
  ]);
  const outboundNumbers = await getCoopFuturoPhoneNumbers();
  const liveCallsEnabled = isElevenLabsLiveCallsEnabled();
  const blockers: string[] = [];

  if (!agent) blockers.push('coop_futuro_agent_not_found');
  if (!configuredAgentId) blockers.push('elevenlabs_agent_id_missing');
  if (!configuredPhoneNumberId) blockers.push('elevenlabs_phone_number_id_missing');
  if (outboundNumbers.length === 0) blockers.push('outbound_phone_number_not_ready');
  if (!liveCallsEnabled) blockers.push('live_calls_disabled');

  return {
    configured,
    liveCallsEnabled,
    providerEgressEnabled: process.env.ELEVENLABS_PROVIDER_EGRESS_ENABLED === 'true',
    configuredAgent: Boolean(configuredAgentId),
    configuredPhoneNumber: Boolean(configuredPhoneNumberId),
    agent: agent ? summarizeAgent(agent) : null,
    agents: agents.map(summarizeAgent),
    phoneNumbers: phoneNumbers.map(summarizePhoneNumber),
    outboundNumbers: outboundNumbers.map(summarizePhoneNumber),
    canMakeOutboundCalls: liveCallsEnabled && Boolean(agent) && outboundNumbers.length > 0,
    blockers,
    dataCatalog: [
      'agents',
      'selected_agent_detail',
      'agent_conversation_config',
      'agent_prompt_metadata',
      'phone_numbers',
      'phone_number_assignment',
      'workflow_presence',
      'whatsapp_account_presence',
    ],
  };
}

export async function initiateOutboundCall(
  agentId: string,
  toNumber: string,
  phoneNumberId: string,
  leadName?: string
) {
  if (!isElevenLabsLiveCallsEnabled()) {
    throw new Error('Llamadas reales deshabilitadas por configuracion');
  }

  const configuredAgentId = getConfiguredCoopFuturoAgentId();
  if (!configuredAgentId || agentId !== configuredAgentId) {
    throw new Error('Solo se permiten campanas con el agente CoopFuturo configurado');
  }

  const phone = await getPhoneNumberById(phoneNumberId);
  if (!phone) {
    throw new Error('Numero de origen no encontrado en ElevenLabs');
  }
  if (phone.assigned_agent?.agent_id !== configuredAgentId) {
    throw new Error('El numero de origen no esta asignado al agente CoopFuturo');
  }
  if (!phone.supports_outbound) {
    throw new Error('El numero de origen no soporta llamadas salientes');
  }

  const body: Record<string, unknown> = {
    agent_id: agentId,
    agent_phone_number_id: phoneNumberId,
    to_number: toNumber.startsWith('+') ? toNumber : `+${toNumber.replace(/\D/g, '')}`,
  };

  if (leadName) {
    body.conversation_initiation_client_data = {
      dynamic_variables: { name: leadName, customer_name: leadName },
    };
  }

  return elevenLabsFetch(outboundEndpoint(phone.provider), {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

function outboundEndpoint(provider: string): string {
  if (provider === 'sip_trunk') {
    return '/convai/sip-trunk/outbound-call';
  }
  return '/convai/twilio/outbound-call';
}

function summarizeAgent(agent: ElevenLabsAgent): SafeElevenLabsAgent {
  const config = agent.conversation_config || {};
  const agentConfig = getRecord(config.agent);
  const prompt = getRecord(agentConfig.prompt);
  const tools = Array.isArray(prompt.tools) ? prompt.tools : [];
  const knowledgeBase = Array.isArray(prompt.knowledge_base) ? prompt.knowledge_base : [];

  return {
    id: safeProviderRef(agent.agent_id),
    safeId: safeProviderRef(agent.agent_id),
    name: agent.name,
    archived: Boolean(agent.archived),
    language: stringOrNull(agentConfig.language),
    llm: stringOrNull(prompt.llm),
    hasFirstMessage: Boolean(agentConfig.first_message),
    hasSystemPrompt: Boolean(prompt.prompt),
    toolNames: tools.map((tool) => getRecord(tool).name).filter(Boolean).map(String),
    toolCount: tools.length,
    knowledgeBaseCount: knowledgeBase.length,
    phoneNumberCount: Array.isArray(agent.phone_numbers) ? agent.phone_numbers.length : 0,
    whatsappAccountCount: Array.isArray(agent.whatsapp_accounts) ? agent.whatsapp_accounts.length : 0,
    workflowPresent: Boolean(agent.workflow),
    topLevelFields: Object.keys(agent),
    conversationConfigFields: Object.keys(config),
    promptFields: Object.keys(prompt),
  };
}

function summarizePhoneNumber(phone: ElevenLabsPhoneNumber): SafeElevenLabsPhoneNumber {
  return {
    id: safeProviderRef(phone.phone_number_id),
    safeId: safeProviderRef(phone.phone_number_id),
    label: phone.label,
    provider: phone.provider,
    supportsInbound: Boolean(phone.supports_inbound),
    supportsOutbound: Boolean(phone.supports_outbound),
    assignedAgentName: phone.assigned_agent?.agent_name || null,
    assignedAgentSafeId: phone.assigned_agent?.agent_id
      ? safeProviderRef(phone.assigned_agent.agent_id)
      : null,
    displayPhoneRef: maskPhone(phone.phone_number),
  };
}

function getRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

function stringOrNull(value: unknown): string | null {
  return typeof value === 'string' && value.trim() ? value : null;
}

function safeProviderRef(value: string): string {
  if (!value) return 'provider_ref:empty';
  const digest = createHash('sha256').update(value).digest('hex').slice(0, 10);
  return `provider_ref:${digest}`;
}

function maskPhone(value: string): string {
  const digits = value.replace(/\D/g, '');
  if (digits.length < 4) return 'phone_ref:empty';
  return `***${digits.slice(-4)}`;
}
