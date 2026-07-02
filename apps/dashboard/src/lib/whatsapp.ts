import { prisma } from '@/lib/prisma';

const GRAPH_API_VERSION = 'v19.0';

export type WhatsAppConfigData = {
  accessToken: string;
  phoneNumberId: string;
  businessAccountId?: string;
  verifyToken?: string;
};

export async function getWhatsAppConfig(): Promise<WhatsAppConfigData | null> {
  try {
    const config = await prisma.whatsapp_config.findFirst({ orderBy: { id: 'asc' } });
    if (config?.access_token && config?.phone_number_id) {
      return {
        accessToken: config.access_token,
        phoneNumberId: config.phone_number_id,
        businessAccountId: config.business_account_id,
        verifyToken: config.verify_token,
      };
    }
  } catch {
    // DB unavailable: use environment variables below.
  }

  const accessToken = process.env.WHATSAPP_ACCESS_TOKEN;
  const phoneNumberId = process.env.WHATSAPP_PHONE_NUMBER_ID;
  if (accessToken && phoneNumberId) {
    return {
      accessToken,
      phoneNumberId,
      businessAccountId: process.env.WHATSAPP_BUSINESS_ACCOUNT_ID,
      verifyToken: process.env.WHATSAPP_VERIFY_TOKEN,
    };
  }

  return null;
}

export function isWhatsAppConfigured(
  config: WhatsAppConfigData | null
): config is WhatsAppConfigData {
  return Boolean(config?.accessToken && config?.phoneNumberId);
}

export function isWhatsAppSendEnabled(): boolean {
  return process.env.WHATSAPP_SEND_ENABLED === 'true';
}

export function normalizePhone(phone: string): string {
  return phone.replace(/\D/g, '');
}

export async function sendTextMessage(to: string, text: string) {
  if (!isWhatsAppSendEnabled()) {
    throw new Error('Envio real de WhatsApp deshabilitado por configuracion');
  }

  const config = await getWhatsAppConfig();
  if (!isWhatsAppConfigured(config)) {
    throw new Error('WhatsApp no configurado');
  }

  const url = `https://graph.facebook.com/${GRAPH_API_VERSION}/${config.phoneNumberId}/messages`;
  const response = await fetch(url, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${config.accessToken}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      messaging_product: 'whatsapp',
      to: normalizePhone(to),
      type: 'text',
      text: { body: text },
    }),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error?.message || 'Error al enviar mensaje por WhatsApp');
  }
  return data;
}

type TemplateComponent = {
  type: 'body';
  parameters: Array<{ type: 'text'; text: string }>;
};

export async function sendTemplateMessage(
  to: string,
  templateName: string,
  language: string,
  bodyParams: string[] = []
) {
  if (!isWhatsAppSendEnabled()) {
    throw new Error('Envio real de WhatsApp deshabilitado por configuracion');
  }

  const config = await getWhatsAppConfig();
  if (!isWhatsAppConfigured(config)) {
    throw new Error('WhatsApp no configurado');
  }

  const components: TemplateComponent[] = [];
  if (bodyParams.length > 0) {
    components.push({
      type: 'body',
      parameters: bodyParams.map((text) => ({ type: 'text', text })),
    });
  }

  const url = `https://graph.facebook.com/${GRAPH_API_VERSION}/${config.phoneNumberId}/messages`;
  const response = await fetch(url, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${config.accessToken}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      messaging_product: 'whatsapp',
      to: normalizePhone(to),
      type: 'template',
      template: {
        name: templateName,
        language: { code: language },
        ...(components.length > 0 ? { components } : {}),
      },
    }),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error?.message || 'Error al enviar plantilla por WhatsApp');
  }
  return data;
}

export function fillTemplateContent(content: string, params: string[]): string {
  return content.replace(/\{\{(\d+)\}\}/g, (_, index) => {
    const i = parseInt(index, 10) - 1;
    return params[i] ?? `{{${index}}}`;
  });
}

export async function checkWhatsAppStatus() {
  const config = await getWhatsAppConfig();
  if (!isWhatsAppConfigured(config)) {
    return {
      configured: false,
      source: null as string | null,
      connected: false,
      sendEnabled: isWhatsAppSendEnabled(),
      error: 'Credenciales de WhatsApp no configuradas',
    };
  }

  let source = 'env';
  try {
    const dbConfig = await prisma.whatsapp_config.findFirst({ orderBy: { id: 'asc' } });
    if (dbConfig?.access_token && dbConfig?.phone_number_id) source = 'database';
  } catch {
    source = 'env';
  }

  try {
    const url = `https://graph.facebook.com/${GRAPH_API_VERSION}/${config.phoneNumberId}?fields=display_phone_number,verified_name`;
    const response = await fetch(url, {
      headers: { Authorization: `Bearer ${config.accessToken}` },
    });
    const data = await response.json();
    if (!response.ok) {
      return {
        configured: true,
        source,
        connected: false,
        sendEnabled: isWhatsAppSendEnabled(),
        error: data.error?.message || 'Token o Phone Number ID invalido',
      };
    }
    return {
      configured: true,
      source,
      connected: true,
      sendEnabled: isWhatsAppSendEnabled(),
      displayPhoneNumber: data.display_phone_number,
      verifiedName: data.verified_name,
    };
  } catch (error) {
    return {
      configured: true,
      source,
      connected: false,
      sendEnabled: isWhatsAppSendEnabled(),
      error: error instanceof Error ? error.message : 'Error al conectar con Meta Graph API',
    };
  }
}
