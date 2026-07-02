import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';

export async function GET() {
  try {
    const templates = await prisma.template.findMany({
      orderBy: { createdAt: 'desc' }
    });
    return NextResponse.json({ templates });
  } catch (error) {
    console.error('Error fetching templates:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}

export async function POST(req: Request) {
  try {
    const body = await req.json();
    const { name, content, language } = body;

    const varMatches = content.match(/\{\{(\d+)\}\}/g) || [];
    if (varMatches.length > 0) {
      const indices = varMatches.map((m: string) => parseInt(m.replace(/\D/g, ''), 10));
      const max = Math.max(...indices);
      for (let i = 1; i <= max; i++) {
        if (!indices.includes(i)) {
          return NextResponse.json(
            { error: `Variables Meta deben ser secuenciales. Falta {{${i}}}` },
            { status: 400 }
          );
        }
      }
    }

    const template = await prisma.template.create({
      data: { name, content, language }
    });

    return NextResponse.json({ success: true, template }, { status: 201 });
  } catch (error) {
    console.error('Error creating template:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}
