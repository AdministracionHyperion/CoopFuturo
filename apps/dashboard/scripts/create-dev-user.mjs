/**
 * Crea (o confirma) el usuario demo de asesor en Supabase Auth.
 * Uso: node scripts/create-dev-user.mjs
 *
 * Requiere .env.local con NEXT_PUBLIC_SUPABASE_* y, si el signup está deshabilitado,
 * SUPABASE_SERVICE_ROLE_KEY para admin.createUser.
 */
import { readFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { createClient } from '@supabase/supabase-js';

const DEV_EMAIL = 'asesor.demo@coopfuturo.co';
const DEV_PASSWORD = 'CoopFuturoDemo26!';
const DEV_NAME = 'Asesor Demo';

function loadEnvLocal() {
  const path = resolve(process.cwd(), '.env.local');
  if (!existsSync(path)) return;
  for (const line of readFileSync(path, 'utf8').split('\n')) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const eq = trimmed.indexOf('=');
    if (eq === -1) continue;
    const key = trimmed.slice(0, eq).trim();
    let val = trimmed.slice(eq + 1).trim();
    if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
      val = val.slice(1, -1);
    }
    if (!process.env[key]) process.env[key] = val;
  }
}

loadEnvLocal();

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const publishable =
  process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY ||
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY;

if (!url || !publishable) {
  console.error('Faltan NEXT_PUBLIC_SUPABASE_URL y PUBLISHABLE_KEY en .env.local');
  process.exit(1);
}

async function main() {
  if (serviceKey) {
    const admin = createClient(url, serviceKey, {
      auth: { persistSession: false, autoRefreshToken: false },
    });

    const { data, error } = await admin.auth.admin.createUser({
      email: DEV_EMAIL,
      password: DEV_PASSWORD,
      email_confirm: true,
      user_metadata: { full_name: DEV_NAME, role: 'admin' },
    });

    if (error && !/already|registered|exists/i.test(error.message)) {
      console.error('admin.createUser:', error.message);
      process.exit(1);
    }

    const userId = data?.user?.id;
    if (userId) {
      await admin.from('profiles').upsert({
        id: userId,
        email: DEV_EMAIL,
        full_name: DEV_NAME,
        role: 'admin',
      });
    } else {
      const { data: list } = await admin.auth.admin.listUsers();
      const existing = list?.users?.find((u) => u.email === DEV_EMAIL);
      if (existing) {
        await admin.from('profiles').upsert({
          id: existing.id,
          email: DEV_EMAIL,
          full_name: DEV_NAME,
          role: 'admin',
        });
      }
    }

    console.log('Usuario listo (service role):');
    console.log('  Email:', DEV_EMAIL);
    console.log('  Password:', DEV_PASSWORD);
    return;
  }

  const anon = createClient(url, publishable);
  const { data, error } = await anon.auth.signUp({
    email: DEV_EMAIL,
    password: DEV_PASSWORD,
    options: { data: { full_name: DEV_NAME, role: 'admin' } },
  });

  if (error) {
    if (/already|registered/i.test(error.message)) {
      const { error: signInError } = await anon.auth.signInWithPassword({
        email: DEV_EMAIL,
        password: DEV_PASSWORD,
      });
      if (!signInError) {
        console.log('El usuario ya existía. Credenciales válidas:');
        console.log('  Email:', DEV_EMAIL);
        console.log('  Password:', DEV_PASSWORD);
        return;
      }
    }
    console.error('signUp:', error.message);
    console.error(
      '\nSi el registro público está deshabilitado, agrega SUPABASE_SERVICE_ROLE_KEY a .env.local y vuelve a ejecutar.'
    );
    process.exit(1);
  }

  if (data.user && !data.session) {
    console.log('Usuario creado. Revisa el correo si Supabase exige confirmación.');
    console.log('  Email:', DEV_EMAIL);
    console.log('  Password:', DEV_PASSWORD);
    console.log('Desactiva "Confirm email" en Auth → Providers → Email para login inmediato.');
    return;
  }

  console.log('Usuario creado y sesión OK:');
  console.log('  Email:', DEV_EMAIL);
  console.log('  Password:', DEV_PASSWORD);
}

main();
