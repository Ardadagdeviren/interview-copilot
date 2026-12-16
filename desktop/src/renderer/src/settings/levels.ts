import type { AnswerLevel, NaturalSpeechLevel } from '../api/settings'

export type LevelOption<T extends string> = { value: T; label: string; description: string }

export const ANSWER_LEVELS: ReadonlyArray<LevelOption<AnswerLevel>> = [
  { value: 'easy', label: 'Kolay', description: 'Soruya göre 1-3 kısa cümle, en basit günlük kelimeler.' },
  { value: 'medium', label: 'Orta', description: 'Soruya göre 1-4 cümle, doğal ve samimi konuşma dili.' },
  { value: 'hard', label: 'Zor', description: 'Ayrıntılı cevap, 8-12 cümle, teknik detay ve rakamlarla.' },
]

export const NATURAL_SPEECH_LEVELS: ReadonlyArray<LevelOption<NaturalSpeechLevel>> = [
  { value: 'light', label: 'Az', description: 'Cevap başına bir-iki "um" veya duraklama; iki cevapta bir küçük düzeltme.' },
  { value: 'medium', label: 'Orta', description: 'Yaklaşık iki cümlede bir takılma, ara sıra küçük bir düzeltme.' },
  { value: 'heavy', label: 'Çok', description: 'Neredeyse her cümlede takılma, her cevapta en az bir düzeltme.' },
]
