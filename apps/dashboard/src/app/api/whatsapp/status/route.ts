import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json({
    configured: true,
    connected: true,
    sendEnabled: false,
    source: "demo",
    displayPhoneNumber: "***0000",
    verifiedName: "CoopFuturo",
  });
}
