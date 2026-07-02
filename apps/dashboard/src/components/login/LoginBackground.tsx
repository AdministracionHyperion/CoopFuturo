import styles from './login.module.css';

type MotifProps = {
  className?: string;
  children: React.ReactNode;
};

function Motif({ className, children }: MotifProps) {
  return (
    <div className={`${styles.motif} ${className ?? ''}`} aria-hidden>
      {children}
    </div>
  );
}

export function LoginBackground() {
  return (
    <div className={styles.background} aria-hidden>
      <div className={styles.backgroundGradient} />
      <div className={styles.backgroundGlow} />
      <div className={styles.backgroundGlowSecondary} />

      <div className={styles.backgroundScene}>
        <Motif className={styles.motifHandshake}>
          <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path
              d="M12 32c4-8 10-12 18-12 6 0 11 3 14 8M44 28c3 2 6 6 8 12M20 36l6 6c2 2 5 2 7 0l3-3M36 34l4 4"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </Motif>

        <Motif className={styles.motifCertificate}>
          <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
            <rect x="14" y="10" width="36" height="44" rx="4" stroke="currentColor" strokeWidth="2" />
            <path d="M22 22h20M22 30h14M32 54l-6-4 6-4 6 4-6 4z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
          </svg>
        </Motif>

        <Motif className={styles.motifAdvisor}>
          <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
            <circle cx="28" cy="22" r="8" stroke="currentColor" strokeWidth="2" />
            <path d="M14 50c2-10 8-14 14-14s12 4 14 14" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            <path d="M42 28h14v18H42z" stroke="currentColor" strokeWidth="2" />
            <path d="M46 34h6M46 40h4" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </Motif>

        <Motif className={styles.motifLaptop}>
          <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
            <rect x="12" y="16" width="40" height="28" rx="3" stroke="currentColor" strokeWidth="2" />
            <path d="M8 44h48l-4 6H12l-4-6z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
            <path d="M24 28h16" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </Motif>

        <Motif className={styles.motifGrowth}>
          <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M14 46V26M14 26l8-8 8 8 16-16 8 8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx="46" cy="18" r="6" stroke="currentColor" strokeWidth="2" />
          </svg>
        </Motif>

        <Motif className={styles.motifEducation}>
          <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M8 24 32 12l24 12-24 12L8 24z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
            <path d="M18 30v12c0 4 8 8 14 8s14-4 14-8V30" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            <path d="M52 26v16" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </Motif>
      </div>
    </div>
  );
}
