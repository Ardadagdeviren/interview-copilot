import type { IconName } from '../ui/Icon'

export type PageId = 'home' | 'profiles' | 'practice' | 'settings'

export type PageInfo = { id: PageId; label: string; icon: IconName }

/** Ana penceredeki menünün sırası. */
export const PAGES: readonly PageInfo[] = [
  { id: 'home', label: 'Ana sayfa', icon: 'home' },
  { id: 'profiles', label: 'Profiller', icon: 'profile' },
  { id: 'practice', label: 'Deneme mülakatı', icon: 'practice' },
  { id: 'settings', label: 'Ayarlar', icon: 'settings' },
]

export const HOME_PAGE: PageId = 'home'
