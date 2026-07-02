import { NextResponse } from "next/server";

export async function POST(_request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;

  return NextResponse.json({
    campaignId: id,
    processed: 0,
    providerEgress: false,
    results: [],
    message: "Llamadas reales bloqueadas en modo demo.",
  });
}
