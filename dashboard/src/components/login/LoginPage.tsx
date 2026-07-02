'use client';

import Image from 'next/image';
import { FormEvent, useState } from 'react';
import { useRouter } from 'next/navigation';
import { createClient } from '@/utils/supabase/client';
import { LoginBackground } from './LoginBackground';
import styles from './login.module.css';

export function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAuthError(null);
    setIsSubmitting(true);

    try {
      const supabase = createClient();
      const { error } = await supabase.auth.signInWithPassword({ email, password });

      if (error) {
        setAuthError(error.message);
        return;
      }

      router.push('/crm');
      router.refresh();
    } catch {
      setAuthError('No se pudo conectar con Supabase. Revisa .env.local');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className={styles.page}>
      <LoginBackground />

      <main className={styles.main}>
        <div className={styles.card}>
          <header className={styles.header}>
            <Image
              src="/brand/logocoopfuturo.jpg"
              alt="CoopFuturo"
              width={56}
              height={56}
              className={styles.logoImage}
              priority
            />
            <div className={styles.headerText}>
              <p className={styles.brand}>CoopFuturo</p>
              <h1 className={styles.title}>Iniciar sesión</h1>
            </div>
          </header>

          <p className={styles.subtitle}>
            Accede al CRM de asesores o al panel administrativo con tu cuenta corporativa.
          </p>

          <form className={styles.form} onSubmit={handleSubmit} noValidate>
            {authError ? (
              <p className={styles.authError} role="alert">
                {authError}
              </p>
            ) : null}
            <div className={styles.field}>
              <label className={styles.label} htmlFor="email">
                Correo electrónico
              </label>
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="email"
                className={styles.input}
                placeholder="nombre@coopfuturo.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className={styles.field}>
              <div className={styles.labelRow}>
                <label className={styles.label} htmlFor="password">
                  Contraseña
                </label>
                <button type="button" className={styles.linkMuted}>
                  ¿Olvidaste tu contraseña?
                </button>
              </div>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                className={styles.input}
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <button type="submit" className={styles.submit} disabled={isSubmitting}>
              {isSubmitting ? 'Ingresando…' : 'Ingresar'}
            </button>
          </form>

          <footer className={styles.footer}>
            <span className={styles.footerDot} aria-hidden />
            Plataforma segura · Uso autorizado
          </footer>
        </div>
      </main>
    </div>
  );
}
