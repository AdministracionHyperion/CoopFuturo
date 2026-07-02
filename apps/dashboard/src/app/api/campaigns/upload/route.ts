import { LeadSchema, normalizeColombianPhone } from "@coopfuturo/contracts";
import { NextResponse } from "next/server";
import { z } from "zod";
import { createCampaign, insertLeads } from "@/lib/repository";

const UploadSchema = z.object({
  campaign_name: z.string().trim().min(1),
  flujo: z.enum(["A", "B"]).optional(),
  leads: z.array(z.record(z.unknown())).min(1)
});

export async function POST(req: Request) {
  const contentType = req.headers.get("content-type") ?? "";
  if (contentType.includes("multipart/form-data")) {
    const formData = await req.formData();
    const name = String(formData.get("name") ?? formData.get("campaign_name") ?? "Campana demo");
    const file = formData.get("file");

    return NextResponse.json({
      campaign_id: `demo_${Date.now()}`,
      inserted: file instanceof File ? 1 : 0,
      provider_egress: false,
      message: `Campana "${name}" creada en modo demo local.`,
      source: "demo",
    });
  }

  const body = contentType.includes("text/csv")
    ? parseCsvUpload(await req.text())
    : await req.json();

  const parsed = UploadSchema.safeParse(body);
  if (!parsed.success) {
    return NextResponse.json({ error: "invalid_upload", issues: parsed.error.issues }, { status: 400 });
  }

  const leads = parsed.data.leads.map((row, index) =>
    LeadSchema.parse({
      lead_id: String(row.lead_id ?? row.id ?? `lead_${Date.now()}_${index}`),
      phone: normalizeColombianPhone(String(row.phone ?? row.telefono ?? "")),
      first_name: String(row.first_name ?? row.nombre ?? row.name ?? "Cliente"),
      flujo: row.flujo ?? parsed.data.flujo ?? "A",
      cupo: String(row.cupo ?? ""),
      universidad: String(row.universidad ?? ""),
      consent: row.consent === undefined ? true : String(row.consent).toLowerCase() === "true",
      metadata: row
    })
  );

  try {
    const campaign = await createCampaign(parsed.data.campaign_name, parsed.data.flujo ?? null);
    await insertLeads(campaign.id, leads);
    return NextResponse.json({
      campaign_id: campaign.campaign_id,
      inserted: leads.length,
      provider_egress: false
    });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "upload_failed" },
      { status: 503 }
    );
  }
}

function parseCsvUpload(text: string) {
  const [headerLine, ...lines] = text.trim().split(/\r?\n/);
  const headers = splitCsvLine(headerLine ?? "");
  const leads = lines.filter(Boolean).map((line) => {
    const values = splitCsvLine(line);
    return Object.fromEntries(headers.map((header, index) => [header, values[index] ?? ""]));
  });
  return {
    campaign_name: "CSV upload",
    leads
  };
}

function splitCsvLine(line: string): string[] {
  const out: string[] = [];
  let current = "";
  let quoted = false;
  for (const char of line) {
    if (char === '"') {
      quoted = !quoted;
    } else if (char === "," && !quoted) {
      out.push(current.trim());
      current = "";
    } else {
      current += char;
    }
  }
  out.push(current.trim());
  return out;
}
