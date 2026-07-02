import { NextResponse } from 'next/server';
import { checkWhatsAppStatus } from '@/lib/whatsapp';

export async function GET() {
  try {
    const status = await checkWhatsAppStatus();
    return NextResponse.json(status, { status: status.configured ? 200 : 503 });
  } catch (error) {
    console.error('Error checking WhatsApp status:', error);
    return NextResponse.json(
      { configured: false, connected: false, error: 'Error interno al verificar WhatsApp' },
      { status: 500 }
    );
  }
}
