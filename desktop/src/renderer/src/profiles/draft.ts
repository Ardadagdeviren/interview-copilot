import type { ProfileInput } from '../api/profiles'

const DRAFT_KEYS: ReadonlyArray<keyof ProfileInput> = ['name', 'cv', 'job_posting', 'company_info', 'projects']

export const UNSAVED_CHANGES_MESSAGE = 'Kaydedilmemiş değişiklikler var. Kaydetmeden devam edilsin mi?'

/** Taslak, kaydedilmiş sürümden farklıysa true. */
export function isDraftDirty(saved: ProfileInput, draft: ProfileInput): boolean {
  return DRAFT_KEYS.some((key) => saved[key] !== draft[key])
}
