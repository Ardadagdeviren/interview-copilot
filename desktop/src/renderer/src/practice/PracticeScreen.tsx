import { useCallback, useEffect, useRef, useState } from 'react'
import { type Interviewer, interviewersApi } from '../api/interviewers'
import { type Profile, profilesApi } from '../api/profiles'
import { UNSAVED_CHANGES_MESSAGE } from '../profiles/draft'
import { InterviewersEditor } from './InterviewersEditor'
import { PracticeRoom } from './PracticeRoom'
import { usePractice } from './usePractice'

type View = 'room' | 'editor'

function toMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'Liste yüklenemedi'
}

export function PracticeScreen() {
  const practice = usePractice()
  const [view, setView] = useState<View>('room')
  const [interviewers, setInterviewers] = useState<readonly Interviewer[]>([])
  const [profiles, setProfiles] = useState<readonly Profile[]>([])
  const [loadError, setLoadError] = useState<string | null>(null)
  const isDirtyRef = useRef(false)
  const isLive = practice.state.phase === 'live'

  const reload = useCallback(async (): Promise<void> => {
    try {
      const [nextInterviewers, nextProfiles] = await Promise.all([interviewersApi.list(), profilesApi.list()])
      setInterviewers(nextInterviewers)
      setProfiles(nextProfiles)
      setLoadError(null)
    } catch (cause) {
      setLoadError(toMessage(cause))
    }
  }, [])

  const isConnected = practice.state.isConnected
  useEffect(() => {
    if (isConnected) void reload()
  }, [isConnected, reload])

  // Kaydedilmemiş mülakatçı taslağı varsa pencere kapanırken sorulur.
  useEffect(() => {
    const handleBeforeUnload = (event: BeforeUnloadEvent): void => {
      if (!isDirtyRef.current) return
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', handleBeforeUnload)
    return () => window.removeEventListener('beforeunload', handleBeforeUnload)
  }, [])

  const showRoom = (): void => {
    if (isDirtyRef.current && !window.confirm(UNSAVED_CHANGES_MESSAGE)) return
    isDirtyRef.current = false
    setView('room')
  }

  return (
    <div className="practice">
      <header className="practice__header">
        <h1>Deneme mülakatı</h1>
        <nav className="segmented segmented--compact" aria-label="Görünüm">
          <button
            type="button"
            className={`segmented__item${view === 'room' ? ' segmented__item--active' : ''}`}
            aria-pressed={view === 'room'}
            onClick={showRoom}
          >
            Mülakat
          </button>
          <button
            type="button"
            className={`segmented__item${view === 'editor' ? ' segmented__item--active' : ''}`}
            aria-pressed={view === 'editor'}
            disabled={isLive}
            onClick={() => setView('editor')}
          >
            Mülakatçılar
          </button>
        </nav>
      </header>
      {!isConnected && <p className="notice">Backend'e bağlanılıyor…</p>}
      {loadError && (
        <p className="answer__error" role="alert">
          {loadError}
        </p>
      )}
      {view === 'room' ? (
        <PracticeRoom
          practice={practice}
          interviewers={interviewers}
          profiles={profiles}
          onEditInterviewers={() => setView('editor')}
        />
      ) : (
        <InterviewersEditor interviewers={interviewers} reload={reload} dirtyRef={isDirtyRef} />
      )}
    </div>
  )
}
