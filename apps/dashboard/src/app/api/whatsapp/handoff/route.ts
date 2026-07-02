import { WhatsAppHandoffSchema } from "@coopfuturo/contracts";
import { NextResponse } from "next/server";
import { enqueueWhatsAppHandoff } from "@/lib/repository";
import { dispatchExternalWhatsAppWebhook } from "@/lib/whatsapp";

export async function POST(req: Request) {
  const parsed = WhatsAppHandoffSchema.safeParse(await req.json());
  if (!parsed.success) {
    return NextResponse.json({ error: "invalid_handoff", issues: parsed.error.issues }, { status: 400 });
  }

  try {
    await enqueueWhatsAppHandoff(parsed.data);
    const dispatch = await dispatchExternalWhatsAppWebhook(parsed.data);
    return NextResponse.json({ queued: true, dispatch });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "handoff_failed" },
      { status: 503 }
    );
  }
}
