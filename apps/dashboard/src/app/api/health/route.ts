import { NextResponse } from "next/server";
import { envFlag } from "@/lib/security";

export function GET() {
  return NextResponse.json({
    status: "ok",
    service: "coopfuturo-dashboard",
    providerEgressEnabled: envFlag("PROVIDER_EGRESS_ENABLED"),
    liveCallsEnabled: envFlag("LIVE_CALLS_ENABLED"),
    whatsappSendEnabled: envFlag("WHATSAPP_SEND_ENABLED"),
    whatsappRpaEnabled: envFlag("ENABLE_WHATSAPP_RPA") && envFlag("WHATSAPP_RPA_CONFIRM_SEND")
  });
}
