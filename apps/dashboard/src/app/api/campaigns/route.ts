import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';
import * as xlsx from 'xlsx';
import {
  getConfiguredCoopFuturoAgentId,
  getConfiguredCoopFuturoPhoneNumberId,
} from '@/lib/elevenlabs';

export async function GET() {
  try {
    const campaigns = await prisma.campaigns.findMany({
      include: {
        templates: true,
        _count: { select: { leads: true } }
      },
      orderBy: { created_at: 'desc' }
    });
    return NextResponse.json({
      campaigns: campaigns.map((c) => ({
        ...c,
        id: Number(c.id),
        template_id: c.template_id ? Number(c.template_id) : null,
        templates: c.templates ? { ...c.templates, id: Number(c.templates.id) } : null,
      })),
    });
  } catch (error) {
    console.error('Error fetching campaigns:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}

export async function POST(req: Request) {
  try {
    const formData = await req.formData();
    const name = formData.get('name') as string;
    const templateId = formData.get('templateId') as string;
    const file = formData.get('file') as File;
    const agentId = getConfiguredCoopFuturoAgentId();
    const phoneNumberId = getConfiguredCoopFuturoPhoneNumberId();

    if (!file || !name || !templateId || !agentId || !phoneNumberId) {
      return NextResponse.json({ error: 'Missing required fields' }, { status: 400 });
    }

    const arrayBuffer = await file.arrayBuffer();
    const buffer = Buffer.from(arrayBuffer);

    // Leer el excel
    const workbook = xlsx.read(buffer, { type: 'buffer' });
    const sheetName = workbook.SheetNames[0];
    if (!sheetName) {
      return NextResponse.json({ error: 'El archivo Excel no tiene hojas.' }, { status: 400 });
    }
    const sheet = workbook.Sheets[sheetName];
    if (!sheet) {
      return NextResponse.json({ error: 'No se pudo leer la hoja del Excel.' }, { status: 400 });
    }
    // Se espera que el excel tenga columnas: Nombre, Telefono
    const rows = xlsx.utils.sheet_to_json<{ Nombre: string; Telefono: string }>(sheet);

    // Crear campaña
    const campaign = await prisma.campaigns.create({
      data: {
        name,
        template_id: BigInt(templateId),
        agent_id: agentId,
        phone_number_id: phoneNumberId,
      }
    });

    // Guardar los leads
    const leadsData = rows.map(row => ({
      name: row.Nombre || 'Desconocido',
      phone: String(row.Telefono || ''),
      campaign_id: campaign.id
    })).filter(l => l.phone.trim() !== '');

    if (leadsData.length > 0) {
      await prisma.leads.createMany({ data: leadsData });
    }

    return NextResponse.json({ success: true, campaignId: Number(campaign.id), leadsCount: leadsData.length }, { status: 201 });
  } catch (error) {
    console.error('Error creating campaign:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}
