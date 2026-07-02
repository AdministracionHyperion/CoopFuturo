import Image from 'next/image';
import { getContactAvatarSrc } from '@/lib/crm/contact-avatars';
import inboxStyles from './crm-inbox.module.css';
import chatStyles from './crm-chat.module.css';

function initials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? '')
    .join('');
}

type Size = 'sm' | 'md' | 'lg' | 'thread';

type Props = {
  name: string;
  phone: string;
  size?: Size;
  hot?: boolean;
};

const sizes: Record<Size, number> = {
  sm: 44,
  md: 44,
  lg: 56,
  thread: 48,
};

export function CrmContactAvatar({ name, phone, size = 'md', hot }: Props) {
  const src = getContactAvatarSrc(phone);
  const px = sizes[size];

  if (size === 'thread') {
    if (src) {
      return (
        <Image
          src={src}
          alt={`Foto de ${name}`}
          width={px}
          height={px}
          className={`${chatStyles.threadAvatar} ${inboxStyles.threadAvatarPhoto}`}
          unoptimized
        />
      );
    }
    return <div className={chatStyles.threadAvatar}>{name.slice(0, 1)}</div>;
  }

  const className = [
    size === 'lg' ? inboxStyles.avatarLarge : inboxStyles.avatar,
    hot && size === 'lg' ? inboxStyles.avatarHot : '',
    src ? inboxStyles.avatarPhoto : '',
  ]
    .filter(Boolean)
    .join(' ');

  if (src) {
    return <Image src={src} alt={`Foto de ${name}`} width={px} height={px} className={className} unoptimized />;
  }

  return (
    <div className={className} aria-hidden>
      {initials(name)}
    </div>
  );
}
