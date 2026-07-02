import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';
import { getCoopFuturoResources } from '@/lib/elevenlabs';
import { checkWhatsAppStatus } from '@/lib/whatsapp';

export async function GET() {
  const [crmMetrics, elevenLabs, whatsapp] = await Promise.all([
    getCrmMetrics(),
    getCoopFuturoResources().catch((error) => ({
      configured: Boolean(process.env.ELEVENLABS_API_KEY),
      error: error instanceof Error ? error.message : 'Error al consultar ElevenLabs',
      liveCallsEnabled: false,
      providerEgressEnabled: false,
      agent: null,
      agents: [],
      phoneNumbers: [],
      outboundNumbers: [],
      canMakeOutboundCalls: false,
      blockers: ['elevenlabs_request_failed'],
      dataCatalog: [],
    })),
    checkWhatsAppStatus().catch((error) => ({
      configured: false,
      connected: false,
      sendEnabled: false,
      error: error instanceof Error ? error.message : 'Error al verificar WhatsApp',
    })),
  ]);

  return NextResponse.json({
    generatedAt: new Date().toISOString(),
    metrics: crmMetrics,
    elevenLabs,
    whatsapp,
  });
}

async function getCrmMetrics() {
  try {
    const [
      campaignCount,
      leadCount,
      pendingLeads,
      calledLeads,
      failedLeads,
      messageCount,
      outboundMessages,
      inboundMessages,
      recentMessages,
      recentCampaigns,
    ] = await Promise.all([
      prisma.campaigns.count(),
      prisma.leads.count(),
      prisma.leads.count({ where: { status: 'nuevo' } }),
      prisma.leads.count({ where: { status: { not: 'nuevo' } } }),
      prisma.leads.count({ where: { status: 'perdido' } }),
      prisma.messages.count(),
      prisma.messages.count({ where: { direction: 'outbound' } }),
      prisma.messages.count({ where: { direction: 'inbound' } }),
      prisma.messages.findMany({
        take: 8,
        orderBy: { created_at: 'desc' },
        select: {
          id: true,
          phone: true,
          body: true,
          direction: true,
          status: true,
          created_at: true,
          leads: { select: { name: true } },
        },
      }),
      prisma.campaigns.findMany({
        take: 5,
        orderBy: { created_at: 'desc' },
        include: { templates: true, _count: { select: { leads: true } } },
      }),
    ]);

    const contactRate = leadCount > 0 ? calledLeads / leadCount : 0;
    const failureRate = leadCount > 0 ? failedLeads / leadCount : 0;

    return {
      databaseReady: true,
      campaignCount,
      leadCount,
      pendingLeads,
      calledLeads,
      failedLeads,
      messageCount,
      outboundMessages,
      inboundMessages,
      contactRate,
      failureRate,
      recentMessages: recentMessages.map((message) => ({
        id: Number(message.id),
        contactName: message.leads?.name || 'Contacto',
        phoneRef: maskPhone(message.phone),
        preview: message.body.slice(0, 96),
        direction: message.direction,
        status: message.status,
        createdAt: message.created_at,
      })),
      recentCampaigns: recentCampaigns.map((campaign) => ({
        id: Number(campaign.id),
        name: campaign.name,
        status: campaign.status,
        templateName: campaign.templates?.name || '(sin plantilla)',
        leadCount: campaign._count.leads,
      })),
    };
  } catch (error) {
    return {
      databaseReady: false,
      error: error instanceof Error ? error.message : 'Base de datos no disponible',
      campaignCount: 0,
      leadCount: 0,
      pendingLeads: 0,
      calledLeads: 0,
      failedLeads: 0,
      messageCount: 0,
      outboundMessages: 0,
      inboundMessages: 0,
      contactRate: 0,
      failureRate: 0,
      recentMessages: [],
      recentCampaigns: [],
    };
  }
}

function maskPhone(value: string): string {
  const digits = value.replace(/\D/g, '');
  if (digits.length < 4) return '***';
  return `***${digits.slice(-4)}`;
}
