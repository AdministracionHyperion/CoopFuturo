import { NextResponse } from "next/server";
import { z } from "zod";
import { createCampaign, listCampaigns } from "@/lib/repository";

const demoCampaigns = [
  {
    id: 1,
    campaign_id: "demo_continuacion_2026",
    name: "Continuacion semestre 2026",
    status: "RUNNING",
    total_leads: "11000",
    created_at: new Date().toISOString(),
    template: { name: "continuacion_preaprobado" },
    _count: { leads: 11000 },
  },
  {
    id: 2,
    campaign_id: "demo_reactivacion_2026",
    name: "Reactivacion base fria",
    status: "DRAFT",
    total_leads: "20000",
    created_at: new Date(Date.now() - 86_400_000).toISOString(),
    template: { name: "reactivacion_empatica" },
    _count: { leads: 20000 },
  },
];

const CreateCampaignSchema = z.object({
  name: z.string().trim().min(1),
  flujo: z.enum(["A", "B"]).nullable().optional()
});

export async function GET() {
  try {
    return NextResponse.json({ campaigns: await listCampaigns() });
  } catch (error) {
    console.warn("Using demo campaigns because database is unavailable:", error);
    return NextResponse.json({ campaigns: demoCampaigns, source: "demo" });
  }
}

export async function POST(req: Request) {
  const body = CreateCampaignSchema.safeParse(await req.json());
  if (!body.success) {
    return NextResponse.json({ error: "invalid_campaign", issues: body.error.issues }, { status: 400 });
  }

  try {
    const campaign = await createCampaign(body.data.name, body.data.flujo ?? null);
    return NextResponse.json({ campaign }, { status: 201 });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "campaign_create_failed" },
      { status: 503 }
    );
  }
}
