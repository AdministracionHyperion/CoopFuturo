import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json({
    configured: true,
    liveCallsEnabled: false,
    providerEgressEnabled: false,
    agent: {
      safeId: "agent-preview",
      name: "Valerie CoopFuturo",
      language: "es",
      llm: "preview",
      hasFirstMessage: true,
      hasSystemPrompt: true,
      toolCount: 2,
      knowledgeBaseCount: 1,
      workflowPresent: true,
    },
    outboundNumbers: [
      {
        safeId: "phone-preview",
        displayPhoneRef: "***0000",
        label: "CoopFuturo demo",
        provider: "ElevenLabs",
        supportsOutbound: true,
        assignedAgentName: "Valerie CoopFuturo",
      },
    ],
    canMakeOutboundCalls: false,
    blockers: ["provider_egress_disabled", "live_calls_disabled"],
  });
}
