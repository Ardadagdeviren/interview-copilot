import { useCallback, useEffect, useRef, useState } from 'react'
import { EMPTY_PROFILE, type Profile, type ProfileInput, profilesApi } from '../api/profiles'
import { EmptyState } from '../ui/EmptyState'
import { Icon } from '../ui/Icon'
import { PageHeader } from '../ui/PageHeader'
import { useUnsavedChangesGuard } from '../app/useUnsavedChangesGuard'
import { UNSAVED_CHANGES_MESSAGE } from './draft'
import { ProfileAvatar } from './ProfileAvatar'
import { ProfileForm } from './ProfileForm'
import { filledSectionCount, PROFILE_SECTIONS } from './profileDisplay'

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

  useUnsavedChangesGuard('profiles', isDirtyRef)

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
    <div className="page">
      <PageHeader title="Profiller" />
      <div className="profiles">
      <aside className="profiles__list">
        <button type="button" className="button button--primary button--with-icon" onClick={() => select({ kind: 'new' })}>
          <Icon name="plus" size={16} />
          Yeni profil
        </button>
        {profiles.length === 0 ? (
          <p className="placeholder">Henüz profil yok.</p>
        ) : (
          <p className="profiles__count">{profiles.length} profil</p>
        )}
        <ul>
          {profiles.map((profile) => (
            <li key={profile.id}>
              <button
                type="button"
                className={`profiles__item${selected?.id === profile.id ? ' profiles__item--active' : ''}`}
                onClick={() => select({ kind: 'existing', id: profile.id })}
                aria-current={selected?.id === profile.id ? 'true' : undefined}
              >
                <ProfileAvatar id={profile.id} name={profile.name} />
                <span className="profiles__item-text">
                  <span className="profiles__item-name">{profile.name}</span>
                  <span className="profiles__item-meta">
                    {filledSectionCount(profile)}/{PROFILE_SECTIONS.length} bölüm dolu
                  </span>
                </span>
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
        {selection.kind === 'none' && <EmptyState icon="profile" text="Bir profil seç ya da yeni bir tane oluştur." />}
        {selection.kind === 'new' && (
          <>
            <h2>Yeni profil</h2>
            <ProfileForm key="new" initial={EMPTY_PROFILE} isSaving={isSaving} onSave={(data) => void save(data)} onDirtyChange={setIsDirty} />
          </>
        )}
        {selected && (
          <>
            <div className="profiles__title">
              <div className="profiles__title-name">
                <ProfileAvatar id={selected.id} name={selected.name} />
                <h2>{selected.name}</h2>
              </div>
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
    </div>
  )
}
