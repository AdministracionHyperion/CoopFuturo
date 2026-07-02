import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';

const STAGE_ORDER = ['nuevo', 'llamado', 'interesado', 'whatsapp_enviado', 'respondio', 'caliente', 'en_gestion'] as const;

const STAGE_LABELS: Record<(typeof STAGE_ORDER)[number], string> = {
  nuevo: 'Nuevo',
  llamado: 'Llamado',
  interesado: 'Interesado',
  whatsapp_enviado: 'WhatsApp enviado',
  respondio: 'Respondió',
  caliente: 'Caliente',
  en_gestion: 'En gestión',
};

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const flowParam = searchParams.get('flow');
  const flow: 'A' | 'B' | null = flowParam === 'A' || flowParam === 'B' ? flowParam : null;

  try {
    // Embudo acumulado: cuántos leads distintos llegaron al menos a cada etapa,
    // según el historial en lead_events (leads.status solo guarda el estado actual).
    const stageCountsRaw = await prisma.$queryRaw<{ stage: string; count: bigint }[]>`
      SELECT le.to_status::text as stage, COUNT(DISTINCT le.lead_id)::bigint as count
      FROM lead_events le
      JOIN leads l ON l.id = le.lead_id
      WHERE le.to_status = ANY(ARRAY['nuevo','llamado','interesado','whatsapp_enviado','respondio','caliente','en_gestion']::lead_status[])
        AND (${flow}::text IS NULL OR l.flow = ${flow}::campaign_flow)
      GROUP BY le.to_status
    `;

    const countMap = new Map(stageCountsRaw.map((row) => [row.stage, Number(row.count)]));
    const stages = STAGE_ORDER.map((key) => ({ key, label: STAGE_LABELS[key], count: countMap.get(key) ?? 0 }));

    const leadWhere: { flow?: 'A' | 'B' } = flow ? { flow } : {};
    const [totalLeads, hotLeads, won, lost] = await Promise.all([
      prisma.leads.count({ where: leadWhere }),
      prisma.leads.count({ where: { ...leadWhere, status: 'caliente' } }),
      prisma.leads.count({ where: { ...leadWhere, status: 'ganado' } }),
      prisma.leads.count({ where: { ...leadWhere, status: 'perdido' } }),
    ]);

    const respondioReached = countMap.get('respondio') ?? 0;
    const contactRate = totalLeads > 0 ? (respondioReached / totalLeads) * 100 : 0;
    const closeRate = won + lost > 0 ? (won / (won + lost)) * 100 : 0;

    return NextResponse.json({ stages, won, lost, totalLeads, hotLeads, contactRate, closeRate });
  } catch (error) {
    console.error('Error computing funnel:', error);
    return NextResponse.json({ error: 'No se pudo calcular el embudo' }, { status: 500 });
  }
}
