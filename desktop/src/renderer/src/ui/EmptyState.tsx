import { Icon, type IconName } from './Icon'

type Props = { icon: IconName; text: string }

/** Boş alanın ortasında ikonlu kısa bir ipucu. */
export function EmptyState({ icon, text }: Props) {
  return (
    <div className="empty-state">
      <span className="empty-state__icon">
        <Icon name={icon} size={22} />
      </span>
      <p>{text}</p>
    </div>
  )
}
