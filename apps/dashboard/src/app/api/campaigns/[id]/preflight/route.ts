import { NextResponse } from "next/server";
import { getCampaignPreflight } from "@/lib/repository";

export async function POST(_req: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  try {
    const preflight = await getCampaignPreflight(id);
    return NextResponse.json({
      campaign_id: id,
      accepted: Number(preflight.accepted),
      blocked: Number(preflight.blocked),
      provider_egress: false,
      reasons: Number(preflight.blocked) > 0 ? ["consent_or_opt_out_blocks_some_leads"] : []
    });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "preflight_failed" },
      { status: 503 }
    );
  }
}
