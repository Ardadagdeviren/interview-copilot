import { useRef, useState } from 'react'
import {
  EMPTY_INTERVIEWER,
  type Interviewer,
  type InterviewerInput,
  interviewersApi,
} from '../api/interviewers'
import { UNSAVED_CHANGES_MESSAGE } from '../profiles/draft'
import { ProfileAvatar } from '../profiles/ProfileAvatar'
import { InterviewerForm } from './InterviewerForm'
import { interviewerAvatarName, interviewerMeta, toInterviewerInput } from './interviewerDraft'

type Selection = { kind: 'none' } | { kind: 'new' } | { kind: 'existing'; id: number }

type Props = {
  interviewers: readonly Interviewer[]
  reload: () => Promise<void>
  /** Kaydedilmemiş değişiklik varsa ekran değiştirmeden önce sorulabilsin diye. */
  dirtyRef: { current: boolean }
}

function toMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'İşlem başarısız oldu'
}

export function InterviewersEditor({ interviewers, reload, dirtyRef }: Props) {
  const [selection, setSelection] = useState<Selection>(
    interviewers.length === 0 ? { kind: 'new' } : { kind: 'none' },
  )
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const setIsDirty = useRef((isDirty: boolean) => {
    dirtyRef.current = isDirty
  }).current

  const canDiscardDraft = (): boolean => !dirtyRef.current || window.confirm(UNSAVED_CHANGES_MESSAGE)
  const select = (next: Selection): void => {
    if (canDiscardDraft()) setSelection(next)
  }

  const selected =
    selection.kind === 'existing' ? interviewers.find((item) => item.id === selection.id) : undefined

  const run = async (action: () => Promise<Selection>): Promise<void> => {
    setIsSaving(true)
    try {
      const next = await action()
      await reload()
      setSelection(next)
      setError(null)
    } catch (cause) {
      setError(toMessage(cause))
    } finally {
      setIsSaving(false)
    }
  }

  const save = (data: InterviewerInput): void =>
    void run(async () => {
      const saved = selected
        ? await interviewersApi.update(selected.id, data)
        : await interviewersApi.create(data)
      return { kind: 'existing', id: saved.id }
    })

  const duplicate = (interviewer: Interviewer): void => {
    if (!canDiscardDraft()) return
    void run(async () => ({ kind: 'existing', id: (await interviewersApi.duplicate(interviewer.id)).id }))
  }

  const remove = (interviewer: Interviewer): void => {
    if (!window.confirm(`"${interviewer.name}" mülakatçısı silinsin mi? Bu işlem geri alınamaz.`)) return
    void run(async () => {
      await interviewersApi.remove(interviewer.id)
      return { kind: 'none' }
    })
  }

  return (
    <div className="profiles practice__body">
      <aside className="profiles__list">
        <button type="button" className="button button--primary" onClick={() => select({ kind: 'new' })}>
          Yeni mülakatçı
        </button>
        {interviewers.length === 0 ? (
          <p className="placeholder">Henüz mülakatçı yok.</p>
        ) : (
          <p className="profiles__count">{interviewers.length} mülakatçı</p>
        )}
        <ul>
          {interviewers.map((interviewer) => (
            <li key={interviewer.id}>
              <button
                type="button"
                className={`profiles__item${selected?.id === interviewer.id ? ' profiles__item--active' : ''}`}
                onClick={() => select({ kind: 'existing', id: interviewer.id })}
                aria-current={selected?.id === interviewer.id ? 'true' : undefined}
              >
                <ProfileAvatar id={interviewer.id} name={interviewerAvatarName(interviewer.name)} />
                <span className="profiles__item-text">
                  <span className="profiles__item-name">{interviewer.name}</span>
                  <span className="profiles__item-meta">{interviewerMeta(interviewer)}</span>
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
        {selection.kind === 'none' && (
          <p className="placeholder">Düzenlemek için bir mülakatçı seç veya yeni mülakatçı oluştur.</p>
        )}
        {selection.kind === 'new' && (
          <>
            <h2>Yeni mülakatçı</h2>
            <p className="placeholder">
              Kim olduğunu ve hangi iş için görüştüğünüzü yaz; mülakatçı bu bilgilerle konuşur.
            </p>
            <InterviewerForm
              key="new"
              initial={EMPTY_INTERVIEWER}
              isSaving={isSaving}
              onSave={save}
              onDirtyChange={setIsDirty}
            />
          </>
        )}
        {selected && (
          <>
            <div className="profiles__title">
              <div className="profiles__title-name">
                <ProfileAvatar id={selected.id} name={interviewerAvatarName(selected.name)} />
                <h2>{selected.name}</h2>
              </div>
              <div className="header__actions">
                <button type="button" className="button" disabled={isSaving} onClick={() => duplicate(selected)}>
                  Kopyala
                </button>
                <button
                  type="button"
                  className="button button--danger"
                  disabled={isSaving}
                  onClick={() => remove(selected)}
                >
                  Sil
                </button>
              </div>
            </div>
            <InterviewerForm
              key={`${selected.id}-${selected.updated_at}`}
              initial={toInterviewerInput(selected)}
              isSaving={isSaving}
              onSave={save}
              onDirtyChange={setIsDirty}
            />
          </>
        )}
      </main>
    </div>
  )
}
