import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';
import { getWhatsAppConfig, normalizePhone } from '@/lib/whatsapp';

type MetaMessage = {
  from: string;
  type: string;
  text?: { body: string };
  id?: string;
};

export async function POST(req: Request) {
  try {
    const body = await req.json();

    if (body.object !== 'whatsapp_business_account') {
      return NextResponse.json({ success: true }, { status: 200 });
    }

    for (const entry of body.entry || []) {
      for (const change of entry.changes || []) {
        const value = change.value;
        if (!value?.messages) continue;

        for (const msg of value.messages as MetaMessage[]) {
          if (msg.type !== 'text' || !msg.text?.body) continue;

          const phone = normalizePhone(msg.from);
          const text = msg.text.body;

          const lead = await prisma.lead.findFirst({
            where: { phone: { contains: phone.slice(-10) } },
            orderBy: { createdAt: 'desc' },
          });

          await prisma.message.create({
            data: {
              phone,
              text,
              direction: 'INBOUND',
              status: 'RECEIVED',
              leadId: lead?.id,
            },
          });
        }
      }
    }

    return NextResponse.json({ success: true }, { status: 200 });
  } catch (error) {
    console.error('Error in WhatsApp webhook:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}

export async function GET(req: Request) {
  const { searchParams } = new URL(req.url);
  const mode = searchParams.get('hub.mode');
  const token = searchParams.get('hub.verify_token');
  const challenge = searchParams.get('hub.challenge');

  let verifyToken = process.env.WHATSAPP_VERIFY_TOKEN;
  try {
    const config = await getWhatsAppConfig();
    verifyToken = config?.verifyToken || verifyToken;
  } catch {
    // BD no disponible: usar token de entorno como fallback
  }

  if (mode === 'subscribe' && token && verifyToken && token === verifyToken) {
    return new NextResponse(challenge, { status: 200 });
  }

  return NextResponse.json({ error: 'Invalid verification token' }, { status: 403 });
}
