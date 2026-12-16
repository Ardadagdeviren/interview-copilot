import type { ProfileInput } from '../api/profiles'

/** Komşu id'lerin renkleri belirgin ayrışsın diye altın açıya yakın bir adım. */
const HUE_STEP = 137
const FULL_CIRCLE = 360
const MAX_INITIALS = 2

export const PROFILE_SECTIONS = ['cv', 'job_posting', 'company_info', 'projects'] as const

/** Profil adından avatar için en fazla iki baş harf üretir. */
export function profileInitials(name: string): string {
  const letters = name
    .split(/\s+/)
    .map((word) => word.match(/\p{L}|\p{N}/u)?.[0])
    .filter((letter): letter is string => letter !== undefined)
    .slice(0, MAX_INITIALS)
  return letters.length > 0 ? letters.join('').toLocaleUpperCase('tr-TR') : '?'
}

/** Her profile kalıcı ve birbirinden ayrışan bir renk tonu verir. */
export function profileHue(id: number): number {
  return (((id * HUE_STEP) % FULL_CIRCLE) + FULL_CIRCLE) % FULL_CIRCLE
}

/** Doldurulmuş içerik bölümü (CV, ilan, şirket, projeler) sayısı. */
export function filledSectionCount(profile: ProfileInput): number {
  return PROFILE_SECTIONS.filter((key) => profile[key].trim().length > 0).length
}
