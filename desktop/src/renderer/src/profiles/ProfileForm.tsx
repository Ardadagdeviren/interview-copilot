import { type FormEvent, useEffect, useState } from 'react'
import type { ProfileInput } from '../api/profiles'
import { isDraftDirty } from './draft'

type Props = {
  initial: ProfileInput
  isSaving: boolean
  onSave: (data: ProfileInput) => void
  /** Taslak kaydedilmiş sürümden farklılaşınca veya eşitlenince çağrılır. */
  onDirtyChange: (isDirty: boolean) => void
}

const TEXT_FIELDS: ReadonlyArray<{ key: keyof ProfileInput; label: string; hint: string }> = [
  { key: 'cv', label: 'CV', hint: 'Deneyim, eğitim, yetenekler' },
  { key: 'job_posting', label: 'İş ilanı', hint: 'İlan metni ve aranan nitelikler' },
  { key: 'company_info', label: 'Şirket bilgisi', hint: 'Şirket, ürün, kültür' },
  { key: 'projects', label: 'Projelerim', hint: 'Anlatmak istediğin projeler ve sonuçları' },
]

export function ProfileForm({ initial, isSaving, onSave, onDirtyChange }: Props) {
  const [draft, setDraft] = useState<ProfileInput>(initial)
  const isNameMissing = draft.name.trim() === ''
  const isDirty = isDraftDirty(initial, draft)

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
      <label className="field">
        <span className="field__label">Profil adı</span>
        <input
          type="text"
          value={draft.name}
          maxLength={200}
          placeholder="Backend Developer - X Şirketi"
          onChange={(event) => setDraft({ ...draft, name: event.target.value })}
        />
      </label>
      {TEXT_FIELDS.map(({ key, label, hint }) => (
        <label key={key} className="field">
          <span className="field__label">{label}</span>
          <textarea
            value={draft[key]}
            placeholder={hint}
            rows={6}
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
