import { NextResponse } from "next/server";
import { z } from "zod";
import { createCampaign, listCampaigns } from "@/lib/repository";

const CreateCampaignSchema = z.object({
  name: z.string().trim().min(1),
  flujo: z.enum(["A", "B"]).nullable().optional()
});

export async function GET() {
  try {
    return NextResponse.json({ campaigns: await listCampaigns() });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "database_unavailable" },
      { status: 503 }
    );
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
