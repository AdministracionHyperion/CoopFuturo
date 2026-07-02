import type { Lead, PostCallWebhook, WhatsAppHandoff } from "@coopfuturo/contracts";
import { query } from "./db";

export async function listCampaigns() {
  const result = await query<{
    campaign_id: string;
    name: string;
    status: string;
    total_leads: string;
    created_at: Date;
  }>(
    `select c.campaign_id, c.name, c.status, count(l.id)::text as total_leads, c.created_at
       from campaigns c
       left join leads l on l.campaign_id = c.id
      group by c.id
      order by c.created_at desc`
  );
  return result.rows;
}

export async function createCampaign(name: string, flujo: "A" | "B" | null) {
  const campaignId = `camp_${Date.now()}`;
  const result = await query<{ id: number; campaign_id: string }>(
    `insert into campaigns (campaign_id, name, flujo, status)
     values ($1, $2, $3, 'draft')
     returning id, campaign_id`,
    [campaignId, name, flujo]
  );
  const row = result.rows[0];
  if (!row) throw new Error("campaign_create_failed");
  return row;
}

export async function insertLeads(campaignPk: number, leads: Lead[]) {
  for (const lead of leads) {
    await query(
      `insert into leads
       (campaign_id, lead_id, phone, first_name, flujo, cupo, universidad, consent, status, metadata)
       values ($1, $2, $3, $4, $5, $6, $7, $8, 'pending', $9)
       on conflict (lead_id) do update set
         phone = excluded.phone,
         first_name = excluded.first_name,
         flujo = excluded.flujo,
         cupo = excluded.cupo,
         universidad = excluded.universidad,
         consent = excluded.consent,
         metadata = excluded.metadata,
         updated_at = now()`,
      [
        campaignPk,
        lead.lead_id,
        lead.phone,
        lead.first_name,
        lead.flujo,
        lead.cupo,
        lead.universidad,
        lead.consent,
        JSON.stringify(lead.metadata)
      ]
    );
  }
}

export async function getCampaignPreflight(campaignId: string) {
  const result = await query<{ total: string; accepted: string; blocked: string }>(
    `select
       count(*)::text as total,
       count(*) filter (where consent is true and status not in ('opted_out'))::text as accepted,
       count(*) filter (where consent is false or status in ('opted_out'))::text as blocked
       from leads l
       join campaigns c on c.id = l.campaign_id
      where c.campaign_id = $1`,
    [campaignId]
  );
  return result.rows[0] ?? { total: "0", accepted: "0", blocked: "0" };
}

export async function recordPostCall(payload: PostCallWebhook) {
  await query(
    `insert into provider_events (provider, event_type, external_id, payload)
     values ('elevenlabs', 'post_call', $1, $2)
     on conflict (provider, external_id, event_type) do nothing`,
    [payload.conversation_id, JSON.stringify(payload)]
  );

  const nextStatus = payload.quiere_continuar ? "whatsapp_pending" : "not_interested";
  await query(
    `update leads
        set status = $2,
            updated_at = now()
      where lead_id = $1`,
    [payload.lead_id, nextStatus]
  );

  await query(
    `insert into call_attempts
      (lead_id, conversation_id, flujo, outcome, quiere_continuar)
     values ($1, $2, $3, $4, $5)
     on conflict (conversation_id) do nothing`,
    [
      payload.lead_id,
      payload.conversation_id,
      payload.flujo,
      payload.quiere_continuar ? "interested" : "not_interested",
      payload.quiere_continuar
    ]
  );
}

export async function enqueueWhatsAppHandoff(payload: WhatsAppHandoff) {
  await query(
    `insert into whatsapp_handoffs
      (lead_id, phone, first_name, flujo, conversation_id, adapter_mode, status, payload)
     values ($1, $2, $3, $4, $5, $6, 'pending', $7)
     on conflict (conversation_id) do nothing`,
    [
      payload.lead_id,
      payload.phone,
      payload.first_name,
      payload.flujo,
      payload.conversation_id,
      payload.adapter_mode,
      JSON.stringify(payload)
    ]
  );
}
