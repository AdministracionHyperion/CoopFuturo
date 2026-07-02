import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';
import { isWhatsAppSendEnabled, normalizePhone, sendTextMessage } from '@/lib/whatsapp';

export async function GET(req: Request) {
  try {
    const { searchParams } = new URL(req.url);
    const phone = searchParams.get('phone');

    if (phone) {
      const normalized = normalizePhone(phone);
      const messages = await prisma.message.findMany({
        where: { phone: normalized },
        orderBy: { createdAt: 'asc' },
      });

      const lead = await prisma.lead.findFirst({
        where: { phone: { contains: normalized.slice(-10) } },
        orderBy: { createdAt: 'desc' },
      });

      return NextResponse.json({
        phone: normalized,
        name: lead?.name || normalized,
        messages,
      });
    }

    const allMessages = await prisma.message.findMany({
      orderBy: { createdAt: 'desc' },
    });

    const conversationMap = new Map<
      string,
      { phone: string; name: string; lastMsg: string; lastAt: Date; unread: number }
    >();

    for (const msg of allMessages) {
      if (conversationMap.has(msg.phone)) continue;

      const lead = await prisma.lead.findFirst({
        where: { phone: { contains: msg.phone.slice(-10) } },
        orderBy: { createdAt: 'desc' },
      });

      const unread = allMessages.filter(
        (m) => m.phone === msg.phone && m.direction === 'INBOUND' && m.status === 'RECEIVED'
      ).length;

      conversationMap.set(msg.phone, {
        phone: msg.phone,
        name: lead?.name || msg.phone,
        lastMsg: msg.text.slice(0, 60) + (msg.text.length > 60 ? '...' : ''),
        lastAt: msg.createdAt,
        unread,
      });
    }

    const conversations = Array.from(conversationMap.values()).sort(
      (a, b) => b.lastAt.getTime() - a.lastAt.getTime()
    );

    return NextResponse.json({ conversations });
  } catch (error) {
    console.error('Error fetching chat:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}

export async function POST(req: Request) {
  try {
    const body = await req.json();
    const { phone, text } = body;

    if (!phone || !text?.trim()) {
      return NextResponse.json({ error: 'Teléfono y mensaje son requeridos' }, { status: 400 });
    }

    if (!isWhatsAppSendEnabled()) {
      return NextResponse.json(
        {
          error: 'Envio real de WhatsApp deshabilitado por configuracion',
          blocked: true,
        },
        { status: 403 }
      );
    }

    const normalized = normalizePhone(phone);
    await sendTextMessage(normalized, text.trim());

    let message = {
      id: Date.now(),
      phone: normalized,
      text: text.trim(),
      direction: 'OUTBOUND',
      status: 'SENT',
      createdAt: new Date().toISOString(),
    };

    try {
      const lead = await prisma.lead.findFirst({
        where: { phone: { contains: normalized.slice(-10) } },
        orderBy: { createdAt: 'desc' },
      });

      const saved = await prisma.message.create({
        data: {
          phone: normalized,
          text: text.trim(),
          direction: 'OUTBOUND',
          status: 'SENT',
          leadId: lead?.id,
        },
      });
      message = {
        id: saved.id,
        phone: saved.phone,
        text: saved.text,
        direction: saved.direction,
        status: saved.status,
        createdAt: saved.createdAt.toISOString(),
      };
    } catch (dbError) {
      console.warn('Mensaje enviado pero no guardado en BD:', dbError);
    }

    return NextResponse.json({ success: true, message }, { status: 201 });
  } catch (error) {
    console.error('Error sending chat message:', error);
    const msg = error instanceof Error ? error.message : 'Internal Server Error';
    return NextResponse.json({ error: msg }, { status: 500 });
  }
}
