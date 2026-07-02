import { NextResponse } from 'next/server';
import { getCoopFuturoResources } from '@/lib/elevenlabs';

export async function GET() {
  try {
    if (!process.env.ELEVENLABS_API_KEY) {
      return NextResponse.json({
        configured: false,
        error: 'ELEVENLABS_API_KEY no configurada en .env',
        agent: null,
        phoneNumbers: [],
        outboundNumbers: [],
        canMakeOutboundCalls: false,
      });
    }

    const resources = await getCoopFuturoResources();
    return NextResponse.json(resources);
  } catch (error) {
    console.error('Error verifying ElevenLabs resources:', error);
    const message = error instanceof Error ? error.message : 'Error al consultar ElevenLabs';
    return NextResponse.json(
      {
        configured: true,
        error: message,
        agent: null,
        phoneNumbers: [],
        outboundNumbers: [],
        canMakeOutboundCalls: false,
      },
      { status: 502 }
    );
  }
}
