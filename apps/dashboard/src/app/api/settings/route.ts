import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json({
    config: {
      phoneNumberId: "preview-phone-number-id",
      businessAccountId: "preview-waba-id",
      accessTokenConfigured: false,
      verifyTokenConfigured: false,
    },
  });
}

export async function POST() {
  return NextResponse.json({
    config: {
      phoneNumberId: "preview-phone-number-id",
      businessAccountId: "preview-waba-id",
      accessTokenConfigured: true,
      verifyTokenConfigured: true,
    },
  });
}
