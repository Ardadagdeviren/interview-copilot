import type { ProfileInput } from '../api/profiles'

const DRAFT_KEYS: ReadonlyArray<keyof ProfileInput> = ['name', 'cv', 'job_posting', 'company_info', 'projects']

/** Profil adı için karakter sınırı (backend: MAX_NAME_LENGTH). */
export const MAX_NAME_LENGTH = 200

/** CV, ilan, şirket ve proje alanlarının karakter sınırı (backend: MAX_FIELD_LENGTH). */
export const MAX_FIELD_LENGTH = 10_000

export const TEXT_FIELD_KEYS: ReadonlyArray<Exclude<keyof ProfileInput, 'name'>> = [
  'cv',
  'job_posting',
  'company_info',
  'projects',
]

export const UNSAVED_CHANGES_MESSAGE = 'Kaydedilmemiş değişiklikler var. Kaydetmeden devam edilsin mi?'

/** Taslak, kaydedilmiş sürümden farklıysa true. */
export function isDraftDirty(saved: ProfileInput, draft: ProfileInput): boolean {
  return DRAFT_KEYS.some((key) => saved[key] !== draft[key])
}

/** Sınır düşmeden önce kaydedilmiş uzun metinlerde true: kaydetmeden önce kısaltılmalı. */
export function hasOverLimitField(draft: ProfileInput): boolean {
  return TEXT_FIELD_KEYS.some((key) => draft[key].length > MAX_FIELD_LENGTH)
}
