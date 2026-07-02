import styles from '@/components/crm/crm-shell.module.css';

export default function CrmInboxPage() {
  return (
    <section className={styles.placeholder}>
      <h2 className={styles.placeholderTitle}>Bandeja</h2>
      <p className={styles.placeholderText}>
        Aquí verás los leads calientes y pendientes de tomar. La lista se conectará a Supabase en la
        siguiente pantalla.
      </p>
    </section>
  );
}
