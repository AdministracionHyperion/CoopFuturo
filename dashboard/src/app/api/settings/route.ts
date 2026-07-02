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
    const config = await prisma.whatsapp_config.findFirst({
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
    const existingConfig = await prisma.whatsapp_config.findFirst();

    const access_token = clean(body.accessToken) || existingConfig?.access_token || '';
    const phone_number_id = clean(body.phoneNumberId);
    const business_account_id = clean(body.businessAccountId);
    const verify_token = clean(body.verifyToken) || existingConfig?.verify_token || '';

    const saved = existingConfig
      ? await prisma.whatsapp_config.update({
          where: { id: existingConfig.id },
          data: { access_token, phone_number_id, business_account_id, verify_token },
        })
      : await prisma.whatsapp_config.create({
          data: { access_token, phone_number_id, business_account_id, verify_token },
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
    phone_number_id?: string;
    business_account_id?: string;
    verify_token?: string;
    access_token?: string;
    updated_at?: Date;
  };

  return {
    phoneNumberId: item.phone_number_id || '',
    businessAccountId: item.business_account_id || '',
    accessTokenConfigured: Boolean(item.access_token),
    verifyTokenConfigured: Boolean(item.verify_token),
    updatedAt: item.updated_at,
  };
}
