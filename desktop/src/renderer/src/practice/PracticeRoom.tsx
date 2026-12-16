import { useEffect, useRef, useState } from 'react'
import type { Interviewer } from '../api/interviewers'
import type { Profile } from '../api/profiles'
import { DEFAULT_MIC_ID, resolveMicId } from '../audio/microphones'
import { useMicrophones } from '../audio/useMicrophones'
import { FeedbackReport } from './FeedbackReport'
import { hasCandidateAnswer, type PracticeState } from './practiceReducer'
import type { Practice } from './usePractice'

const INTERVIEWER_KEY = 'practice.interviewerId'
const CANDIDATE_KEY = 'practice.candidateId'
const MIC_KEY = 'practice.micId'
const NO_CANDIDATE = ''

type Props = {
  practice: Practice
  interviewers: readonly Interviewer[]
  profiles: readonly Profile[]
  onEditInterviewers: () => void
}

function readStored(key: string): string {
  try {
    return localStorage.getItem(key) ?? ''
  } catch {
    return ''
  }
}

function store(key: string, value: string): void {
  try {
    localStorage.setItem(key, value)
  } catch {
    console.error('Seçim kaydedilemedi')
  }
}

type TalkView = 'report' | 'transcript'

function statusText(state: PracticeState): string {
  if (state.feedbackStatus === 'loading') return 'Geri bildirim hazırlanıyor…'
  if (state.phase === 'starting') return 'Başlatılıyor…'
  if (state.phase === 'ended') return 'Mülakat bitti.'
  if (state.phase !== 'live') return 'Hazır olunca mülakatı başlat.'
  if (state.turn === 'candidate') return 'Sıra sende: cevabını söyle. Bitirip susunca sıra mülakatçıya geçer.'
  return `${state.interviewerName ?? 'Mülakatçı'} konuşuyor…`
}

export function PracticeRoom({ practice, interviewers, profiles, onEditInterviewers }: Props) {
  const { state } = practice
  const microphones = useMicrophones()
  const [interviewerId, setInterviewerId] = useState(() => readStored(INTERVIEWER_KEY))
  const [candidateId, setCandidateId] = useState(() => readStored(CANDIDATE_KEY))
  const [storedMicId, setStoredMicId] = useState(() => readStored(MIC_KEY))
  const micId = resolveMicId(storedMicId, microphones)
  const transcriptEnd = useRef<HTMLDivElement | null>(null)
  const [talkView, setTalkView] = useState<TalkView>('report')

  const interviewer = interviewers.find((item) => String(item.id) === interviewerId) ?? interviewers[0]
  const candidate = profiles.find((item) => String(item.id) === candidateId)
  const isLive = state.phase === 'live'
  const isBusy = isLive || state.phase === 'starting'
  const isCandidateTurn = isLive && state.turn === 'candidate'
  const canRequestFeedback = !isBusy && state.feedbackStatus === 'idle' && hasCandidateAnswer(state)
  const feedback = state.feedbackStatus === 'ready' ? state.feedback : null
  const isShowingReport = feedback !== null && talkView === 'report'

  useEffect(() => {
    transcriptEnd.current?.scrollIntoView({ block: 'end' })
  }, [state.lines])

  const choose = (key: string, setter: (value: string) => void) => (value: string) => {
    setter(value)
    store(key, value)
  }

  const requestFeedback = (): void => {
    setTalkView('report')
    practice.requestFeedback()
  }

  const start = (): void => {
    if (!interviewer) return
    setTalkView('report')
    void practice.start(interviewer.id, candidate?.id ?? null, micId)
  }

  return (
    <div className="practice__body practice-room">
      <section className="practice-room__setup">
        <label className="field">
          <span className="field__label">Mülakatçı</span>
          <select
            value={interviewer?.id ?? ''}
            disabled={isBusy || interviewers.length === 0}
            onChange={(event) => choose(INTERVIEWER_KEY, setInterviewerId)(event.target.value)}
          >
            {interviewers.length === 0 && <option value="">Önce mülakatçı oluştur</option>}
            {interviewers.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field__label">Mülakatçı CV'ni görsün mü?</span>
          <select
            value={candidate?.id ?? NO_CANDIDATE}
            disabled={isBusy}
            onChange={(event) => choose(CANDIDATE_KEY, setCandidateId)(event.target.value)}
          >
            <option value={NO_CANDIDATE}>Hayır, CV'mi görmesin</option>
            {profiles.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field__label">Mikrofon</span>
          <select
            value={micId}
            disabled={isBusy}
            onChange={(event) => choose(MIC_KEY, setStoredMicId)(event.target.value)}
          >
            <option value={DEFAULT_MIC_ID}>Varsayılan mikrofon</option>
            {microphones.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <div className="practice-room__actions">
          <button type="button" className="button" disabled={isBusy} onClick={onEditInterviewers}>
            Mülakatçıları düzenle
          </button>
          {isBusy ? (
            <button type="button" className="button button--danger" onClick={practice.stop}>
              Bitir
            </button>
          ) : (
            <button
              type="button"
              className="button button--primary"
              disabled={!state.isConnected || !interviewer}
              onClick={start}
            >
              Mülakatı başlat
            </button>
          )}
        </div>
        <p className="placeholder practice-room__hint">
          Önce Copilot'ta mülakatı başlat. Mülakatçının sesi hoparlörden çıkar, söyledikleri de Copilot'a
          doğrudan gider: Copilot onu gerçek bir görüşmedeki gibi duyar, çevirir ve cevap önerir. Mülakatçı
          konuşurken mikrofona düşen ses yok sayılır.
        </p>
      </section>

      <section className="practice-room__talk">
        <div className={`practice-room__status${isCandidateTurn ? ' practice-room__status--you' : ''}`} role="status">
          <span>{statusText(state)}</span>
          {isCandidateTurn && (
            <button type="button" className="button button--primary" onClick={practice.doneSpeaking}>
              Bitirdim
            </button>
          )}
          {canRequestFeedback && (
            <button type="button" className="button button--primary" onClick={requestFeedback}>
              Geri bildirim al
            </button>
          )}
          {feedback && (
            <nav className="segmented segmented--compact" aria-label="Görünüm">
              <button
                type="button"
                className={`segmented__item${isShowingReport ? ' segmented__item--active' : ''}`}
                aria-pressed={isShowingReport}
                onClick={() => setTalkView('report')}
              >
                Rapor
              </button>
              <button
                type="button"
                className={`segmented__item${isShowingReport ? '' : ' segmented__item--active'}`}
                aria-pressed={!isShowingReport}
                onClick={() => setTalkView('transcript')}
              >
                Konuşma
              </button>
            </nav>
          )}
        </div>
        {state.error && (
          <div className="notice" role="alert">
            <span>{state.error}</span>
            <button type="button" className="button" onClick={practice.dismissError}>
              Tamam
            </button>
          </div>
        )}
        {isShowingReport && feedback ? (
          <div className="practice-room__transcript">
            <FeedbackReport feedback={feedback} />
          </div>
        ) : (
          <div className="practice-room__transcript">
            {state.lines.length === 0 && <p className="placeholder">Konuşma burada görünecek.</p>}
            {state.lines.map((line) => (
              <p key={line.id} className={`practice-line practice-line--${line.role}${line.isFinal ? '' : ' practice-line--live'}`}>
                <span className="practice-line__who">
                  {line.role === 'interviewer' ? (state.interviewerName ?? 'Mülakatçı') : 'Sen'}
                </span>
                {line.text}
              </p>
            ))}
            <div ref={transcriptEnd} />
          </div>
        )}
      </section>
    </div>
  )
}
