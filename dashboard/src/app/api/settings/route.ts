import { NextResponse } from 'next/server';
import { prisma } from '@/lib/prisma';

type SettingsBody = {
  accessToken?: string;
  phoneNumberId?: string;
  businessAccountId?: string;
  verifyToken?: string;
};

export async function GET() {
  try {
    const config = await prisma.whatsAppConfig.findFirst({
      orderBy: { id: 'asc' },
    });
    return NextResponse.json({ config: sanitizeConfig(config) });
  } catch (error) {
    console.error('Error fetching settings:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}

export async function POST(req: Request) {
  try {
    const body = (await req.json()) as SettingsBody;
    const existingConfig = await prisma.whatsAppConfig.findFirst();

    const accessToken = clean(body.accessToken) || existingConfig?.accessToken || '';
    const phoneNumberId = clean(body.phoneNumberId);
    const businessAccountId = clean(body.businessAccountId);
    const verifyToken = clean(body.verifyToken) || existingConfig?.verifyToken || '';

    const saved = existingConfig
      ? await prisma.whatsAppConfig.update({
          where: { id: existingConfig.id },
          data: { accessToken, phoneNumberId, businessAccountId, verifyToken },
        })
      : await prisma.whatsAppConfig.create({
          data: { accessToken, phoneNumberId, businessAccountId, verifyToken },
        });

    return NextResponse.json(
      { success: true, message: 'Settings saved', config: sanitizeConfig(saved) },
      { status: 200 }
    );
  } catch (error) {
    console.error('Error saving settings:', error);
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 });
  }
}

function clean(value: unknown): string {
  return typeof value === 'string' ? value.trim() : '';
}

function sanitizeConfig(config: unknown) {
  if (!config || typeof config !== 'object') return {};
  const item = config as {
    phoneNumberId?: string;
    businessAccountId?: string;
    verifyToken?: string;
    accessToken?: string;
    updatedAt?: Date;
  };

  return {
    phoneNumberId: item.phoneNumberId || '',
    businessAccountId: item.businessAccountId || '',
    accessTokenConfigured: Boolean(item.accessToken),
    verifyTokenConfigured: Boolean(item.verifyToken),
    updatedAt: item.updatedAt,
  };
}
