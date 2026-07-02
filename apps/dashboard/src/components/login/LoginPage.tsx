'use client';

import Image from 'next/image';
import { FormEvent, useState } from 'react';
import { useRouter } from 'next/navigation';
import { LoginBackground } from './LoginBackground';
import styles from './login.module.css';

type DemoAccess = {
  id: 'direccion' | 'asesor';
  label: string;
  email: string;
  route: string;
  description: string;
};

const demoAccess: DemoAccess[] = [
  {
    id: 'direccion',
    label: 'Direccion',
    email: 'direccion@coopfuturo.com',
    route: '/dashboard/embudo',
    description: 'Indicadores, embudo, llamadas, asesores y ROI.',
  },
  {
    id: 'asesor',
    label: 'Asesor',
    email: 'asesor@coopfuturo.com',
    route: '/crm',
    description: 'Bandeja, clientes asignados y conversaciones.',
  },
];

export function LoginPage() {
  const router = useRouter();
  const [selectedAccess, setSelectedAccess] = useState<DemoAccess>(demoAccess[0]!);
  const [email, setEmail] = useState(demoAccess[0]!.email);
  const [password, setPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setIsSubmitting(true);
    window.setTimeout(() => {
      window.localStorage.setItem('pulso-demo-role', selectedAccess.id);
      setIsSubmitting(false);
      router.push(selectedAccess.route);
    }, 600);
  };

  const handleAccessChange = (access: DemoAccess) => {
    setSelectedAccess(access);
    setEmail(access.email);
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
              <h1 className={styles.title}>Iniciar sesion</h1>
            </div>
          </header>

          <p className={styles.subtitle}>
            Entra a PULSO con un perfil demo para revisar el panel que corresponde a cada usuario.
          </p>

          <div className={styles.roleGrid} role="group" aria-label="Perfil demo">
            {demoAccess.map((access) => {
              const active = selectedAccess.id === access.id;
              return (
                <button
                  key={access.id}
                  type="button"
                  className={`${styles.roleOption} ${active ? styles.roleOptionActive : ''}`}
                  onClick={() => handleAccessChange(access)}
                >
                  <span className={styles.roleLabel}>{access.label}</span>
                  <span className={styles.roleDescription}>{access.description}</span>
                </button>
              );
            })}
          </div>

          <form className={styles.form} onSubmit={handleSubmit} noValidate>
            <div className={styles.field}>
              <label className={styles.label} htmlFor="email">
                Correo electronico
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
                  Contrasena
                </label>
                <span className={styles.demoHint}>Demo local: cualquier valor</span>
              </div>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                className={styles.input}
                placeholder="********"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <button type="submit" className={styles.submit} disabled={isSubmitting}>
              {isSubmitting ? 'Ingresando...' : `Ingresar como ${selectedAccess.label}`}
            </button>
          </form>

          <footer className={styles.footer}>
            <span className={styles.footerDot} aria-hidden />
            Plataforma segura / Uso autorizado
          </footer>
        </div>
      </main>
    </div>
  );
}
