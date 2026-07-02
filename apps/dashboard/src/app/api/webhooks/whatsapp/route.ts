import { NextResponse } from "next/server";

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const challenge = searchParams.get("hub.challenge");
  return new Response(challenge ?? "ok", { status: 200 });
}

export async function POST() {
  return NextResponse.json({ ok: true, mode: "demo" });
}
