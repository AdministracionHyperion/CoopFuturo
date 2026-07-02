import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';
import * as xlsx from 'xlsx';
import {
  getConfiguredCoopFuturoAgentId,
  getConfiguredCoopFuturoPhoneNumberId,
} from '@/lib/elevenlabs';

export async function GET() {
  try {
    const campaigns = await prisma.campaign.findMany({
      include: {
        template: true,
        _count: { select: { leads: true } }
      },
      orderBy: { createdAt: 'desc' }
    });
    return NextResponse.json({ campaigns });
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
    const sheet = workbook.Sheets[sheetName];
    // Se espera que el excel tenga columnas: Nombre, Telefono
    const rows = xlsx.utils.sheet_to_json<{ Nombre: string; Telefono: string }>(sheet);

    // Crear campaña
    const campaign = await prisma.campaign.create({
      data: {
        name,
        templateId: parseInt(templateId, 10),
        agentId,
        phoneNumberId,
      }
    });

    // Guardar los leads
    const leadsData = rows.map(row => ({
      name: row.Nombre || 'Desconocido',
      phone: String(row.Telefono || ''),
      campaignId: campaign.id
    })).filter(l => l.phone.trim() !== '');

    if (leadsData.length > 0) {
      await prisma.lead.createMany({ data: leadsData });
    }

    return NextResponse.json({ success: true, campaignId: campaign.id, leadsCount: leadsData.length }, { status: 201 });
  } catch (error) {
    console.error('Error creating campaign:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}
