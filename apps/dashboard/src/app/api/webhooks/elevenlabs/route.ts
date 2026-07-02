import { PostCallWebhookSchema, WhatsAppHandoffSchema } from "@coopfuturo/contracts";
import { NextResponse } from "next/server";
import { enqueueWhatsAppHandoff, recordPostCall } from "@/lib/repository";
import { verifySignedPayload } from "@/lib/security";
import { dispatchExternalWhatsAppWebhook } from "@/lib/whatsapp";

export async function POST(req: Request) {
  const rawBody = await req.text();
  const secret = process.env.ELEVENLABS_WEBHOOK_SECRET?.trim();
  if (!secret) {
    return NextResponse.json({ error: "elevenlabs_webhook_secret_required" }, { status: 503 });
  }

  const signature =
    req.headers.get("elevenlabs-signature") ??
    req.headers.get("x-elevenlabs-signature") ??
    req.headers.get("x-coopfuturo-signature");

  if (!verifySignedPayload(rawBody, signature, secret)) {
    return NextResponse.json({ error: "invalid_signature" }, { status: 401 });
  }

  const parsed = PostCallWebhookSchema.safeParse(JSON.parse(rawBody));
  if (!parsed.success) {
    return NextResponse.json({ error: "invalid_post_call_payload", issues: parsed.error.issues }, { status: 400 });
  }

  try {
    await recordPostCall(parsed.data);

    if (!parsed.data.quiere_continuar) {
      return NextResponse.json({
        processed: true,
        whatsapp_handoff: false,
        reason: "lead_did_not_opt_in"
      });
    }

    const handoff = WhatsAppHandoffSchema.parse({
      ...parsed.data,
      source: "elevenlabs_post_call",
      adapter_mode: "webhook"
    });
    await enqueueWhatsAppHandoff(handoff);
    const dispatch = await dispatchExternalWhatsAppWebhook(handoff);

    return NextResponse.json({
      processed: true,
      whatsapp_handoff: true,
      dispatch
    });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "post_call_processing_failed" },
      { status: 503 }
    );
  }
}
