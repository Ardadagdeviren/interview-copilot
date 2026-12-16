export type PageId = 'home' | 'profiles' | 'practice' | 'settings'

export type PageInfo = { id: PageId; label: string; icon: string }

/** Ana penceredeki menünün sırası. */
export const PAGES: readonly PageInfo[] = [
  { id: 'home', label: 'Ana sayfa', icon: '⌂' },
  { id: 'profiles', label: 'Profiller', icon: '◉' },
  { id: 'practice', label: 'Deneme mülakatı', icon: '◎' },
  { id: 'settings', label: 'Ayarlar', icon: '⚙' },
]

export const HOME_PAGE: PageId = 'home'
