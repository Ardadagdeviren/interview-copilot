import { type FormEvent, useEffect, useState } from 'react'
import type { ProfileInput } from '../api/profiles'
import { MAX_FIELD_LENGTH, MAX_NAME_LENGTH, TEXT_FIELD_KEYS, hasOverLimitField, isDraftDirty } from './draft'

type Props = {
  initial: ProfileInput
  isSaving: boolean
  onSave: (data: ProfileInput) => void
  /** Taslak kaydedilmiş sürümden farklılaşınca veya eşitlenince çağrılır. */
  onDirtyChange: (isDirty: boolean) => void
}

const FIELD_TEXT: Readonly<Record<(typeof TEXT_FIELD_KEYS)[number], { label: string; hint: string }>> = {
  cv: { label: 'CV', hint: 'Deneyim, eğitim, yetenekler' },
  job_posting: { label: 'İş ilanı', hint: 'İlan metni ve aranan nitelikler' },
  company_info: { label: 'Şirket bilgisi', hint: 'Şirket, ürün, kültür' },
  projects: { label: 'Projelerim', hint: 'Anlatmak istediğin projeler ve sonuçları' },
}

const countFormatter = new Intl.NumberFormat('tr-TR')

/** Sayaç yalnız sınıra yaklaşınca görünür; boş alanlarda kalabalık yapmasın. */
const COUNTER_VISIBLE_RATIO = 0.8

export function ProfileForm({ initial, isSaving, onSave, onDirtyChange }: Props) {
  const [draft, setDraft] = useState<ProfileInput>(initial)
  const isNameMissing = draft.name.trim() === ''
  const isDirty = isDraftDirty(initial, draft)
  const isOverLimit = hasOverLimitField(draft)

  useEffect(() => {
    onDirtyChange(isDirty)
  }, [isDirty, onDirtyChange])

  useEffect(() => () => onDirtyChange(false), [onDirtyChange])

  const submit = (event: FormEvent): void => {
    event.preventDefault()
    if (!isNameMissing && !isOverLimit) onSave(draft)
  }

  return (
    <form className="profile-form" onSubmit={submit}>
      <label className="field">
        <span className="field__label">Profil adı</span>
        <input
          type="text"
          value={draft.name}
          maxLength={MAX_NAME_LENGTH}
          placeholder="Backend Developer - X Şirketi"
          onChange={(event) => setDraft({ ...draft, name: event.target.value })}
        />
      </label>
      {TEXT_FIELD_KEYS.map((key) => {
        const length = draft[key].length
        const isFieldOverLimit = length > MAX_FIELD_LENGTH
        const isCounterVisible = length >= MAX_FIELD_LENGTH * COUNTER_VISIBLE_RATIO
        return (
          <label key={key} className="field">
            <span className="field__label">{FIELD_TEXT[key].label}</span>
            <textarea
              value={draft[key]}
              placeholder={FIELD_TEXT[key].hint}
              maxLength={MAX_FIELD_LENGTH}
              onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}
            />
            {isCounterVisible && (
              <span className={`field__counter${isFieldOverLimit ? ' field__counter--over' : ''}`}>
                {countFormatter.format(length)} / {countFormatter.format(MAX_FIELD_LENGTH)}
                {isFieldOverLimit && ' · Sınırı aşıyor, kaydetmek için kısalt'}
              </span>
            )}
          </label>
        )
      })}
      <div className="profile-form__actions">
        <button type="submit" className="button button--primary" disabled={isNameMissing || isOverLimit || isSaving}>
          {isSaving ? 'Kaydediliyor…' : isDirty ? 'Kaydet •' : 'Kaydet'}
        </button>
      </div>
    </form>
  )
}
