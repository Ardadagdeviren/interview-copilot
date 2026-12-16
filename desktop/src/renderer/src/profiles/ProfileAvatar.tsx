import type { CSSProperties } from 'react'
import { profileHue, profileInitials } from './profileDisplay'

type Props = {
  id: number
  name: string
  size?: 'sm' | 'md'
}

/** Profilin baş harfleri, her profile özgü renkte bir daire içinde. */
export function ProfileAvatar({ id, name, size = 'md' }: Props) {
  const style = { '--avatar-hue': profileHue(id) } as CSSProperties
  return (
    <span className={`profile-avatar profile-avatar--${size}`} style={style} aria-hidden="true">
      {profileInitials(name)}
    </span>
  )
}
