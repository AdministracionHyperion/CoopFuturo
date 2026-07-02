import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';
import { isWhatsAppSendEnabled, normalizePhone, sendTextMessage } from '@/lib/whatsapp';

export async function GET(req: Request) {
  try {
    const { searchParams } = new URL(req.url);
    const phone = searchParams.get('phone');

    if (phone) {
      const normalized = normalizePhone(phone);
      const messages = await prisma.messages.findMany({
        where: { phone: normalized },
        orderBy: { created_at: 'asc' },
      });

      const lead = await prisma.leads.findFirst({
        where: { phone: { contains: normalized.slice(-10) } },
        orderBy: { created_at: 'desc' },
      });

      return NextResponse.json({
        phone: normalized,
        name: lead?.name || normalized,
        messages: messages.map((m) => ({ ...m, id: Number(m.id), text: m.body })),
      });
    }

    const allMessages = await prisma.messages.findMany({
      orderBy: { created_at: 'desc' },
    });

    const conversationMap = new Map<
      string,
      { phone: string; name: string; lastMsg: string; lastAt: Date; unread: number }
    >();

    for (const msg of allMessages) {
      if (conversationMap.has(msg.phone)) continue;

      const lead = await prisma.leads.findFirst({
        where: { phone: { contains: msg.phone.slice(-10) } },
        orderBy: { created_at: 'desc' },
      });

      const unread = allMessages.filter(
        (m) => m.phone === msg.phone && m.direction === 'inbound' && m.status === 'received'
      ).length;

      conversationMap.set(msg.phone, {
        phone: msg.phone,
        name: lead?.name || msg.phone,
        lastMsg: msg.body.slice(0, 60) + (msg.body.length > 60 ? '...' : ''),
        lastAt: msg.created_at,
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
      direction: 'outbound',
      status: 'sent',
      createdAt: new Date().toISOString(),
    };

    try {
      const lead = await prisma.leads.findFirst({
        where: { phone: { contains: normalized.slice(-10) } },
        orderBy: { created_at: 'desc' },
      });

      const saved = await prisma.messages.create({
        data: {
          phone: normalized,
          body: text.trim(),
          direction: 'outbound',
          status: 'sent',
          lead_id: lead?.id,
        },
      });
      message = {
        id: Number(saved.id),
        phone: saved.phone,
        text: saved.body,
        direction: saved.direction,
        status: saved.status,
        createdAt: saved.created_at.toISOString(),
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
