import { ANSWER_LEVELS } from '../settings/levels'
import type { AnswerLevelControl } from './useAnswerLevel'

/** Overlay'de cevap seviyesini (Kolay/Orta/Zor) hızlıca değiştirir. */
export function AnswerLevelPicker({ level, setLevel }: AnswerLevelControl) {
  if (level === null) return null
  return (
    <div className="segmented segmented--compact" role="radiogroup" aria-label="Cevap seviyesi">
      {ANSWER_LEVELS.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={level === option.value}
          title={option.description}
          className={`segmented__item${level === option.value ? ' segmented__item--active' : ''}`}
          onClick={() => setLevel(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}
