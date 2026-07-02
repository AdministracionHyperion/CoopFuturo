import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';
import {
  getConfiguredCoopFuturoAgentId,
  initiateOutboundCall,
  isElevenLabsLiveCallsEnabled,
} from '@/lib/elevenlabs';

export async function POST(
  _req: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await params;
    const campaignId = BigInt(id);

    const campaign = await prisma.campaigns.findUnique({
      where: { id: campaignId },
      include: { leads: { where: { status: 'nuevo' } } },
    });

    if (!campaign) {
      return NextResponse.json({ error: 'Campana no encontrada' }, { status: 404 });
    }

    if (campaign.leads.length === 0) {
      return NextResponse.json({ error: 'No hay contactos pendientes' }, { status: 400 });
    }

    if (!isElevenLabsLiveCallsEnabled()) {
      return NextResponse.json(
        {
          error: 'Llamadas reales deshabilitadas por configuracion',
          blocked: true,
          providerEgress: false,
        },
        { status: 403 }
      );
    }

    if (!campaign.phone_number_id) {
      return NextResponse.json(
        { error: 'La campana no tiene numero de origen configurado' },
        { status: 400 }
      );
    }

    const configuredAgentId = getConfiguredCoopFuturoAgentId();
    if (!configuredAgentId || campaign.agent_id !== configuredAgentId) {
      return NextResponse.json(
        { error: 'Solo se pueden iniciar campanas del agente CoopFuturo' },
        { status: 400 }
      );
    }

    await prisma.campaigns.update({
      where: { id: campaignId },
      data: { status: 'running' },
    });

    const results: Array<{
      leadId: number;
      name: string;
      phoneRef: string;
      status: string;
      error?: string;
    }> = [];

    for (const lead of campaign.leads) {
      try {
        await initiateOutboundCall(
          campaign.agent_id,
          lead.phone,
          campaign.phone_number_id,
          lead.name
        );
        await prisma.leads.update({
          where: { id: lead.id },
          data: { status: 'llamado' },
        });
        results.push({
          leadId: Number(lead.id),
          name: lead.name,
          phoneRef: maskPhone(lead.phone),
          status: 'llamado',
        });
      } catch (err) {
        const errorMsg = err instanceof Error ? err.message : 'Error desconocido';
        await prisma.leads.update({
          where: { id: lead.id },
          data: { status: 'perdido' },
        });
        results.push({
          leadId: Number(lead.id),
          name: lead.name,
          phoneRef: maskPhone(lead.phone),
          status: 'perdido',
          error: errorMsg,
        });
      }
    }

    const hasSuccess = results.some((r) => r.status === 'llamado');

    await prisma.campaigns.update({
      where: { id: campaignId },
      data: { status: hasSuccess ? 'running' : 'draft' },
    });

    return NextResponse.json({
      success: true,
      campaignId: Number(campaignId),
      processed: results.length,
      results,
    });
  } catch (error) {
    console.error('Error starting campaign:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}

function maskPhone(value: string): string {
  const digits = value.replace(/\D/g, '');
  if (digits.length < 4) return '***';
  return `***${digits.slice(-4)}`;
}
