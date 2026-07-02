/** Avatares demo por teléfono (normalizado en metadata o phone exacto del seed). */
export const CONTACT_AVATARS_BY_PHONE: Record<string, string> = {
  '+573001234567': '/crm/avatars/01-camila-rios.png',
  '+573009876543': '/crm/avatars/02-andres-mejia.png',
  '+573001112233': '/crm/avatars/03-laura-gomez.png',
  '+573002223344': '/crm/avatars/04-santiago-duarte.png',
  '+573003334455': '/crm/avatars/05-valentina-herrera.png',
  '+573004445566': '/crm/avatars/06-mateo-castillo.png',
  '+573005556677': '/crm/avatars/07-isabella-vargas.png',
  '+573006667788': '/crm/avatars/08-nicolas-prieto.png',
  '+573007778899': '/crm/avatars/09-mariana-solano.png',
  '+573008889900': '/crm/avatars/10-felipe-rincon.png',
  '+573009990011': '/crm/avatars/11-daniela-ortiz.png',
  '+573001100223': '/crm/avatars/12-juan-mora.png',
};

export function getContactAvatarSrc(phone: string): string | null {
  return CONTACT_AVATARS_BY_PHONE[phone] ?? null;
}
