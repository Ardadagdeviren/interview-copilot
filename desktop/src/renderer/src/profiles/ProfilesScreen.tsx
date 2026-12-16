import { useCallback, useEffect, useRef, useState } from 'react'
import { EMPTY_PROFILE, type Profile, type ProfileInput, profilesApi } from '../api/profiles'
import { UNSAVED_CHANGES_MESSAGE } from './draft'
import { ProfileForm } from './ProfileForm'

type Selection = { kind: 'none' } | { kind: 'new' } | { kind: 'existing'; id: number }

function toMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'İşlem başarısız oldu'
}

export function ProfilesScreen() {
  const [profiles, setProfiles] = useState<readonly Profile[]>([])
  const [selection, setSelection] = useState<Selection>({ kind: 'none' })
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const isDirtyRef = useRef(false)
  const setIsDirty = useCallback((isDirty: boolean) => {
    isDirtyRef.current = isDirty
  }, [])

  // Pencere kapanırken uyarı ana süreçteki will-prevent-unload ile sorulur.
  useEffect(() => {
    const handleBeforeUnload = (event: BeforeUnloadEvent): void => {
      if (!isDirtyRef.current) return
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', handleBeforeUnload)
    return () => window.removeEventListener('beforeunload', handleBeforeUnload)
  }, [])

  const canDiscardDraft = (): boolean => !isDirtyRef.current || window.confirm(UNSAVED_CHANGES_MESSAGE)

  const select = (next: Selection): void => {
    if (canDiscardDraft()) setSelection(next)
  }

  const reload = useCallback(async (): Promise<void> => {
    try {
      setProfiles(await profilesApi.list())
      setError(null)
    } catch (cause) {
      setError(toMessage(cause))
    }
  }, [])

  useEffect(() => {
    void reload()
  }, [reload])

  const selected =
    selection.kind === 'existing' ? profiles.find((profile) => profile.id === selection.id) : undefined

  const run = async (action: () => Promise<Selection>): Promise<void> => {
    setIsSaving(true)
    try {
      const next = await action()
      await reload()
      setSelection(next)
    } catch (cause) {
      setError(toMessage(cause))
    } finally {
      setIsSaving(false)
    }
  }

  const save = (data: ProfileInput): Promise<void> =>
    run(async () => {
      const saved = selected ? await profilesApi.update(selected.id, data) : await profilesApi.create(data)
      return { kind: 'existing', id: saved.id }
    })

  const duplicate = (profile: Profile): Promise<void> | undefined => {
    if (!canDiscardDraft()) return
    return run(async () => ({ kind: 'existing', id: (await profilesApi.duplicate(profile.id)).id }))
  }

  const remove = (profile: Profile): Promise<void> | undefined => {
    if (!window.confirm(`"${profile.name}" profili silinsin mi? Bu işlem geri alınamaz.`)) return
    return run(async () => {
      await profilesApi.remove(profile.id)
      return { kind: 'none' }
    })
  }

  return (
    <div className="profiles">
      <aside className="profiles__list">
        <button type="button" className="button button--primary" onClick={() => select({ kind: 'new' })}>
          Yeni profil
        </button>
        {profiles.length === 0 && <p className="placeholder">Henüz profil yok.</p>}
        <ul>
          {profiles.map((profile) => (
            <li key={profile.id}>
              <button
                type="button"
                className={`profiles__item${selected?.id === profile.id ? ' profiles__item--active' : ''}`}
                onClick={() => select({ kind: 'existing', id: profile.id })}
              >
                {profile.name}
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <main className="profiles__detail">
        {error && (
          <p className="answer__error" role="alert">
            {error}
          </p>
        )}
        {selection.kind === 'none' && <p className="placeholder">Düzenlemek için bir profil seç veya yeni profil oluştur.</p>}
        {selection.kind === 'new' && (
          <>
            <h1>Yeni profil</h1>
            <ProfileForm key="new" initial={EMPTY_PROFILE} isSaving={isSaving} onSave={(data) => void save(data)} onDirtyChange={setIsDirty} />
          </>
        )}
        {selected && (
          <>
            <div className="profiles__title">
              <h1>{selected.name}</h1>
              <div className="header__actions">
                <button type="button" className="button" disabled={isSaving} onClick={() => void duplicate(selected)}>
                  Kopyala
                </button>
                <button type="button" className="button button--danger" disabled={isSaving} onClick={() => void remove(selected)}>
                  Sil
                </button>
              </div>
            </div>
            <ProfileForm
              key={`${selected.id}-${selected.updated_at}`}
              initial={selected}
              isSaving={isSaving}
              onSave={(data) => void save(data)}
              onDirtyChange={setIsDirty}
            />
          </>
        )}
      </main>
    </div>
  )
}
