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
    const campaignId = parseInt(id, 10);

    const campaign = await prisma.campaign.findUnique({
      where: { id: campaignId },
      include: { leads: { where: { status: 'PENDING' } } },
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

    if (!campaign.phoneNumberId) {
      return NextResponse.json(
        { error: 'La campana no tiene numero de origen configurado' },
        { status: 400 }
      );
    }

    const configuredAgentId = getConfiguredCoopFuturoAgentId();
    if (!configuredAgentId || campaign.agentId !== configuredAgentId) {
      return NextResponse.json(
        { error: 'Solo se pueden iniciar campanas del agente CoopFuturo' },
        { status: 400 }
      );
    }

    await prisma.campaign.update({
      where: { id: campaignId },
      data: { status: 'RUNNING' },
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
          campaign.agentId,
          lead.phone,
          campaign.phoneNumberId,
          lead.name
        );
        await prisma.lead.update({
          where: { id: lead.id },
          data: { status: 'CALLED' },
        });
        results.push({
          leadId: lead.id,
          name: lead.name,
          phoneRef: maskPhone(lead.phone),
          status: 'CALLED',
        });
      } catch (err) {
        const errorMsg = err instanceof Error ? err.message : 'Error desconocido';
        await prisma.lead.update({
          where: { id: lead.id },
          data: { status: 'FAILED' },
        });
        results.push({
          leadId: lead.id,
          name: lead.name,
          phoneRef: maskPhone(lead.phone),
          status: 'FAILED',
          error: errorMsg,
        });
      }
    }

    const hasSuccess = results.some((r) => r.status === 'CALLED');

    await prisma.campaign.update({
      where: { id: campaignId },
      data: { status: hasSuccess ? 'RUNNING' : 'DRAFT' },
    });

    return NextResponse.json({
      success: true,
      campaignId,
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
