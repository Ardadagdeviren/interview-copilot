import { type FormEvent, useEffect, useState } from 'react'
import { type InterviewerInput, MAX_QUESTIONS, MIN_QUESTIONS } from '../api/interviewers'
import { clampQuestionCount, isInterviewerDirty, STYLE_OPTIONS, VOICE_OPTIONS } from './interviewerDraft'

type Props = {
  initial: InterviewerInput
  isSaving: boolean
  onSave: (data: InterviewerInput) => void
  /** Taslak kaydedilmiş sürümden farklılaşınca veya eşitlenince çağrılır. */
  onDirtyChange: (isDirty: boolean) => void
}

const QUESTION_COUNTS = Array.from(
  { length: MAX_QUESTIONS - MIN_QUESTIONS + 1 },
  (_, index) => MIN_QUESTIONS + index,
)

type TextKey ='name' | 'title' | 'company' | 'position'
type AreaKey = 'company_info' | 'job_posting' | 'notes'

const SHORT_FIELDS: ReadonlyArray<{ key: TextKey; label: string; placeholder: string }> = [
  { key: 'name', label: 'Mülakatçının adı', placeholder: 'Sarah' },
  { key: 'title', label: 'Unvanı', placeholder: 'HR Manager' },
  { key: 'company', label: 'İşyeri', placeholder: 'Ocean Breeze Resort, Myrtle Beach' },
  { key: 'position', label: 'Pozisyon', placeholder: 'Housekeeping / Server / Front Desk / Lifeguard' },
]

const LONG_FIELDS: ReadonlyArray<{ key: AreaKey; label: string; hint: string }> = [
  { key: 'company_info', label: 'İşyeri bilgisi', hint: 'Lokasyon, konaklama, ulaşım, ekip; senin sorularını buna göre cevaplar' },
  { key: 'job_posting', label: 'İş teklifi', hint: 'Görevler, saatlik ücret, haftalık saat, tarihler; işle ilgili sorular ve rol yapma sahnesi buradan çıkar' },
  { key: 'notes', label: 'Mülakatçıya notlar', hint: 'Ör. "Rol yapmada sinirli bir misafir ol" veya "Hafta sonu çalışma konusunu sıkıştır"' },
]

export function InterviewerForm({ initial, isSaving, onSave, onDirtyChange }: Props) {
  const [draft, setDraft] = useState<InterviewerInput>(initial)
  const isNameMissing = draft.name.trim() === ''
  const isDirty = isInterviewerDirty(initial, draft)

  useEffect(() => {
    onDirtyChange(isDirty)
  }, [isDirty, onDirtyChange])

  useEffect(() => () => onDirtyChange(false), [onDirtyChange])

  const submit = (event: FormEvent): void => {
    event.preventDefault()
    if (!isNameMissing) onSave(draft)
  }

  return (
    <form className="profile-form" onSubmit={submit}>
      <div className="practice-form__grid">
        {SHORT_FIELDS.map(({ key, label, placeholder }) => (
          <label key={key} className="field">
            <span className="field__label">{label}</span>
            <input
              type="text"
              value={draft[key]}
              maxLength={200}
              placeholder={placeholder}
              onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}
            />
          </label>
        ))}
        <label className="field">
          <span className="field__label">Tarz</span>
          <select
            value={draft.style}
            onChange={(event) =>
              setDraft({ ...draft, style: event.target.value as InterviewerInput['style'] })
            }
          >
            {STYLE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field__label">Ses</span>
          <select
            value={draft.voice}
            onChange={(event) =>
              setDraft({ ...draft, voice: event.target.value as InterviewerInput['voice'] })
            }
          >
            {VOICE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field__label">Soru sayısı (takip soruları hariç)</span>
          <select
            value={draft.question_count}
            onChange={(event) =>
              setDraft({ ...draft, question_count: clampQuestionCount(event.target.value, draft.question_count) })
            }
          >
            {QUESTION_COUNTS.map((count) => (
              <option key={count} value={count}>
                {count}
              </option>
            ))}
          </select>
        </label>
      </div>
      {LONG_FIELDS.map(({ key, label, hint }) => (
        <label key={key} className="field">
          <span className="field__label">{label}</span>
          <textarea
            value={draft[key]}
            placeholder={hint}
            rows={5}
            onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}
          />
        </label>
      ))}
      <div className="profile-form__actions">
        <button type="submit" className="button button--primary" disabled={isNameMissing || isSaving}>
          {isSaving ? 'Kaydediliyor…' : isDirty ? 'Kaydet •' : 'Kaydet'}
        </button>
      </div>
    </form>
  )
}
