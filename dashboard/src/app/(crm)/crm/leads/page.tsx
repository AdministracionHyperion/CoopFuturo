import styles from '@/components/crm/crm-shell.module.css';

export default function CrmLeadsPage() {
  return (
    <section className={styles.placeholder}>
      <h2 className={styles.placeholderTitle}>Mis leads</h2>
      <p className={styles.placeholderText}>
        Leads asignados a tu usuario: en gestión, respondidos y cerrados (ganado / perdido).
      </p>
    </section>
  );
}
