import { z } from "zod";

export const LeadFlowSchema = z.enum(["A", "B"]);
export type LeadFlow = z.infer<typeof LeadFlowSchema>;

export const CampaignStatusSchema = z.enum([
  "draft",
  "ready",
  "running",
  "paused",
  "completed",
  "failed"
]);
export type CampaignStatus = z.infer<typeof CampaignStatusSchema>;

export const LeadStatusSchema = z.enum([
  "pending",
  "preflight_blocked",
  "queued",
  "calling",
  "called",
  "interested",
  "not_interested",
  "whatsapp_pending",
  "whatsapp_sent",
  "opted_out",
  "failed"
]);
export type LeadStatus = z.infer<typeof LeadStatusSchema>;

export const WhatsAppAdapterModeSchema = z.enum(["webhook", "rpa", "official"]);
export type WhatsAppAdapterMode = z.infer<typeof WhatsAppAdapterModeSchema>;

export const ProviderActionFlagsSchema = z.object({
  providerEgressEnabled: z.boolean(),
  liveCallsEnabled: z.boolean(),
  whatsappSendEnabled: z.boolean(),
  whatsappRpaEnabled: z.boolean()
});
export type ProviderActionFlags = z.infer<typeof ProviderActionFlagsSchema>;

export const E164PhoneSchema = z
  .string()
  .trim()
  .regex(/^\+[1-9]\d{7,14}$/, "phone must be E.164");

export const LeadSchema = z.object({
  lead_id: z.string().trim().min(1),
  phone: E164PhoneSchema,
  first_name: z.string().trim().min(1),
  flujo: LeadFlowSchema,
  cupo: z.string().trim().optional().default(""),
  universidad: z.string().trim().optional().default(""),
  consent: z.boolean().default(true),
  status: LeadStatusSchema.default("pending"),
  metadata: z.record(z.unknown()).optional().default({})
});
export type Lead = z.infer<typeof LeadSchema>;

export const CampaignSchema = z.object({
  campaign_id: z.string().trim().min(1),
  name: z.string().trim().min(1),
  flujo: LeadFlowSchema.optional(),
  status: CampaignStatusSchema.default("draft"),
  created_at: z.string().datetime()
});
export type Campaign = z.infer<typeof CampaignSchema>;

export const CallPreflightRequestSchema = z.object({
  campaign_id: z.string().trim().min(1),
  leads: z.array(LeadSchema).min(1)
});
export type CallPreflightRequest = z.infer<typeof CallPreflightRequestSchema>;

export const CallPreflightResponseSchema = z.object({
  campaign_id: z.string(),
  accepted: z.number().int().nonnegative(),
  blocked: z.number().int().nonnegative(),
  provider_egress: z.literal(false),
  reasons: z.array(z.string())
});
export type CallPreflightResponse = z.infer<typeof CallPreflightResponseSchema>;

export const PostCallWebhookSchema = z.object({
  lead_id: z.string().trim().min(1),
  phone: E164PhoneSchema,
  first_name: z.string().trim().min(1),
  flujo: LeadFlowSchema,
  quiere_continuar: z.boolean(),
  conversation_id: z.string().trim().min(1),
  ts: z.string().datetime()
});
export type PostCallWebhook = z.infer<typeof PostCallWebhookSchema>;

export const WhatsAppHandoffSchema = PostCallWebhookSchema.extend({
  quiere_continuar: z.literal(true),
  source: z.enum(["elevenlabs_post_call", "manual_dashboard", "test_fixture"]),
  adapter_mode: WhatsAppAdapterModeSchema.default("webhook")
});
export type WhatsAppHandoff = z.infer<typeof WhatsAppHandoffSchema>;

export const ProviderEventSchema = z.object({
  provider: z.enum(["elevenlabs", "meta_whatsapp", "rpa", "system"]),
  event_type: z.string().trim().min(1),
  external_id: z.string().trim().optional(),
  payload: z.record(z.unknown()).default({}),
  received_at: z.string().datetime()
});
export type ProviderEvent = z.infer<typeof ProviderEventSchema>;

export function maskPhone(phone: string): string {
  const digits = phone.replace(/\D/g, "");
  if (digits.length < 4) return "***";
  return `***${digits.slice(-4)}`;
}

export function normalizeColombianPhone(input: string): string {
  const digits = input.replace(/\D/g, "");
  if (digits.startsWith("57") && digits.length === 12) return `+${digits}`;
  if (digits.length === 10) return `+57${digits}`;
  if (input.trim().startsWith("+")) return input.trim();
  return `+${digits}`;
}
