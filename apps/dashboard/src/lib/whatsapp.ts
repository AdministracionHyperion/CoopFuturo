import type { WhatsAppHandoff } from "@coopfuturo/contracts";
import { signBody } from "./security";

export async function dispatchExternalWhatsAppWebhook(payload: WhatsAppHandoff) {
  const url = process.env.WHATSAPP_HANDOFF_WEBHOOK_URL?.trim();
  if (!url) {
    return {
      delivered: false,
      blocked: true,
      reason: "missing_whatsapp_handoff_webhook_url"
    };
  }

  const body = JSON.stringify(payload);
  const headers: Record<string, string> = {
    "content-type": "application/json",
    "x-coopfuturo-source": "dashboard"
  };

  const secret = process.env.WHATSAPP_HANDOFF_WEBHOOK_SECRET?.trim();
  if (secret) {
    headers["x-coopfuturo-signature"] = signBody(body, secret);
  }

  const response = await fetch(url, {
    method: "POST",
    headers,
    body
  });

  return {
    delivered: response.ok,
    blocked: !response.ok,
    reason: response.ok ? "delivered" : `http_${response.status}`
  };
}
