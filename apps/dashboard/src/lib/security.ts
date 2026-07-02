import { createHmac, timingSafeEqual } from "node:crypto";
import { maskPhone } from "@coopfuturo/contracts";

export { maskPhone };

export function envFlag(name: string): boolean {
  return process.env[name]?.trim().toLowerCase() === "true";
}

export function signBody(body: string, secret: string): string {
  return createHmac("sha256", secret).update(body).digest("hex");
}

export function verifySignedPayload(rawBody: string, signature: string | null, secret: string): boolean {
  if (!signature || !secret) return false;

  const parsed = parseSignature(signature);
  const expected = parsed.timestamp
    ? createHmac("sha256", secret).update(`${parsed.timestamp}.${rawBody}`).digest("hex")
    : signBody(rawBody, secret);
  const received = parsed.digest;

  if (!received || expected.length !== received.length) return false;
  return timingSafeEqual(Buffer.from(expected), Buffer.from(received));
}

function parseSignature(signature: string): { timestamp: string | null; digest: string | null } {
  if (!signature.includes("=")) return { timestamp: null, digest: signature.trim() };

  const parts = new Map<string, string>();
  for (const part of signature.split(",")) {
    const [key, value] = part.split("=", 2);
    if (key && value) parts.set(key.trim(), value.trim());
  }

  return {
    timestamp: parts.get("t") ?? null,
    digest: parts.get("v1") ?? parts.get("sha256") ?? null
  };
}
