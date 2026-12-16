import {
  type InterviewerInput,
  type InterviewStyle,
  MAX_QUESTIONS,
  MIN_QUESTIONS,
  type Voice,
} from '../api/interviewers'

const DRAFT_KEYS = [
  'name',
  'title',
  'company',
  'position',
  'company_info',
  'job_posting',
  'notes',
  'style',
  'question_count',
  'voice',
] as const satisfies ReadonlyArray<keyof InterviewerInput>

export const STYLE_OPTIONS: ReadonlyArray<{ value: InterviewStyle; label: string }> = [
  { value: 'friendly', label: 'Samimi' },
  { value: 'formal', label: 'Resmi' },
  { value: 'challenging', label: 'Zorlayıcı' },
]

export const VOICE_OPTIONS: ReadonlyArray<{ value: Voice; label: string }> = [
  { value: 'aura-2-thalia-en', label: 'Thalia (kadın)' },
  { value: 'aura-2-andromeda-en', label: 'Andromeda (kadın)' },
  { value: 'aura-2-apollo-en', label: 'Apollo (erkek)' },
  { value: 'aura-2-arcas-en', label: 'Arcas (erkek)' },
]

/** Taslak, kaydedilmiş sürümden farklıysa true. */
export function isInterviewerDirty(saved: InterviewerInput, draft: InterviewerInput): boolean {
  return DRAFT_KEYS.some((key) => saved[key] !== draft[key])
}

/** Girilen soru sayısını izin verilen aralığa çeker; sayı değilse varsayılanı korur. */
export function clampQuestionCount(raw: string, fallback: number): number {
  const parsed = Number.parseInt(raw, 10)
  if (Number.isNaN(parsed)) return fallback
  return Math.min(MAX_QUESTIONS, Math.max(MIN_QUESTIONS, parsed))
}

/** Sunucunun eklediği alanları atıp yalnızca düzenlenebilir alanları döndürür. */
export function toInterviewerInput(source: InterviewerInput): InterviewerInput {
  return Object.fromEntries(DRAFT_KEYS.map((key) => [key, source[key]])) as InterviewerInput
}
