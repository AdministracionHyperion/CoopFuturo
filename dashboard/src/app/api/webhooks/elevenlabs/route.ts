import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';
import {
  fillTemplateContent,
  isWhatsAppSendEnabled,
  normalizePhone,
  sendTemplateMessage,
  sendTextMessage,
} from '@/lib/whatsapp';

async function findLead(phone: string) {
  try {
    return await prisma.lead.findFirst({
      where: { phone: { contains: phone.slice(-10) } },
      include: { campaign: { include: { template: true } } },
      orderBy: { createdAt: 'desc' },
    });
  } catch {
    return null;
  }
}

async function saveOutboundMessage(
  phone: string,
  text: string,
  status: 'SENT' | 'BLOCKED',
  leadId?: number
) {
  try {
    await prisma.message.create({
      data: {
        phone,
        text,
        direction: 'OUTBOUND',
        status,
        leadId,
      },
    });
    if (leadId && status === 'SENT') {
      await prisma.lead.update({
        where: { id: leadId },
        data: { status: 'MSG_SENT' },
      });
    }
  } catch (error) {
    console.warn('No se pudo guardar mensaje en BD:', error);
  }
}

export async function POST(req: Request) {
  try {
    const body = await req.json();
    const phoneNumber = body.phone_number || body.phoneNumber;
    const name = body.name || 'Cliente';

    if (!phoneNumber) {
      return NextResponse.json({ error: 'Phone number is required' }, { status: 400 });
    }

    const phone = normalizePhone(phoneNumber);
    const lead = await findLead(phone);
    const template = lead?.campaign?.template;
    const messageText = template
      ? fillTemplateContent(template.content, [name, 'CoopFuturo'])
      : `Hola ${name}, te contactamos de CoopFuturo. Segun lo acordado en nuestra llamada, aqui tienes la informacion de tu credito pre-aprobado. Tienes alguna duda?`;

    if (!isWhatsAppSendEnabled()) {
      await saveOutboundMessage(phone, messageText, 'BLOCKED', lead?.id);
      return NextResponse.json({
        success: true,
        whatsappSent: false,
        blocked: true,
        reason: 'whatsapp_send_disabled',
        phoneRef: maskPhone(phone),
      });
    }

    if (template) {
      await sendTemplateMessage(phone, template.name, template.language, [name, 'CoopFuturo']);
    } else {
      await sendTextMessage(phone, messageText);
    }

    await saveOutboundMessage(phone, messageText, 'SENT', lead?.id);

    return NextResponse.json({
      success: true,
      whatsappSent: true,
      phoneRef: maskPhone(phone),
    });
  } catch (error) {
    console.error('Error in ElevenLabs webhook:', error);
    const message = error instanceof Error ? error.message : 'Internal Server Error';
    return NextResponse.json({ error: message }, { status: 500 });
  }
}

function maskPhone(value: string): string {
  const digits = value.replace(/\D/g, '');
  if (digits.length < 4) return '***';
  return `***${digits.slice(-4)}`;
}
