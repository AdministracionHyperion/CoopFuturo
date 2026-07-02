import assert from "node:assert/strict";
import { test } from "node:test";
import {
  LeadSchema,
  PostCallWebhookSchema,
  WhatsAppHandoffSchema,
  maskPhone,
  normalizeColombianPhone
} from "../dist/index.js";

test("normalizes Colombian mobile numbers", () => {
  assert.equal(normalizeColombianPhone("3002555948"), "+573002555948");
  assert.equal(normalizeColombianPhone("+573123408608"), "+573123408608");
});

test("validates a lead contract", () => {
  const lead = LeadSchema.parse({
    lead_id: "lead-1",
    phone: "+573002555948",
    first_name: "Capita",
    flujo: "A"
  });
  assert.equal(lead.status, "pending");
  assert.equal(lead.consent, true);
});

test("requires opt-in before handoff", () => {
  const base = {
    lead_id: "lead-1",
    phone: "+573002555948",
    first_name: "Capita",
    flujo: "B",
    conversation_id: "conv-1",
    ts: "2026-07-02T00:00:00.000Z"
  };
  assert.equal(PostCallWebhookSchema.parse({ ...base, quiere_continuar: false }).quiere_continuar, false);
  assert.throws(() =>
    WhatsAppHandoffSchema.parse({
      ...base,
      quiere_continuar: false,
      source: "elevenlabs_post_call"
    })
  );
});

test("masks phone numbers", () => {
  assert.equal(maskPhone("+573002555948"), "***5948");
});
