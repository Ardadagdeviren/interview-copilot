import type { Addressee, Mode, ProfileSummary, Role, ServerMessage, SessionRole, Source, Speaker } from '../ws/protocol'

export type SourceStatus = 'off' | 'listening' | 'lost'
export type Utterance = {
  id: number
  role: Role
  text: string
  isFinal: boolean
  translation: string | null
  /** Ortak mülakatta etiket gelince dolar. */
  speaker?: Speaker
  addressee?: Addressee | null
}
export type Answer = {
  id: number
  text: string
  status: 'streaming' | 'done' | 'error'
  error: string | null
  /** Mülakatçı rolünde cümlenin Türkçesi. */
  translation?: string
  /** Mülakatçı rolünde mülakatı kapatan son cümle. */
  isClosing?: boolean
}
export type SessionState = {
  connection: 'connecting' | 'open'
  phase: 'idle' | 'starting' | 'live'
  mode: Mode | null
  role: SessionRole
  profile: ProfileSummary | null
  /** Mülakatçı rolünde kullanıcının yerine konuştuğu mülakatçı. */
  interviewerName: string | null
  /** Ortak mülakattaki diğer adayın adı; yoksa null. */
  partnerName: string | null
  sources: Record<Source, SourceStatus>
  utterances: readonly Utterance[]
  answer: Answer | null
  /** Önceki cevaplar, eskiden yeniye. */
  answerHistory: readonly Answer[]
  notice: string | null
  noticeAction: NoticeAction | null
}

export type NoticeAction = 'screen-settings'

export type SessionAction =
  | { type: 'server'; message: ServerMessage }
  | { type: 'connection'; isOpen: boolean }
  | { type: 'starting' }
  | { type: 'notice'; message: string | null; action?: NoticeAction }

const MAX_UTTERANCES = 120
const MAX_ANSWER_HISTORY = 5
const SOURCES_OFF: Record<Source, SourceStatus> = { mic: 'off', system: 'off' }

export const initialSessionState: SessionState = {
  connection: 'connecting',
  phase: 'idle',
  mode: null,
  role: 'candidate',
  profile: null,
  interviewerName: null,
  partnerName: null,
  sources: SOURCES_OFF,
  utterances: [],
  answer: null,
  answerHistory: [],
  notice: null,
  noticeAction: null,
}

function archiveAnswer(history: readonly Answer[], answer: Answer | null): readonly Answer[] {
  if (!answer || answer.text.trim() === '') return history
  return [...history, answer].slice(-MAX_ANSWER_HISTORY)
}

function withTranslation(answer: Answer, id: number, text: string): Answer {
  return answer.id === id ? { ...answer, translation: text } : answer
}

function upsertUtterance(
  utterances: readonly Utterance[],
  message: Extract<ServerMessage, { type: 'transcript' }>,
): readonly Utterance[] {
  const next: Utterance = {
    id: message.id,
    role: message.role,
    text: message.text,
    isFinal: message.is_final,
    translation: null,
  }
  const exists = utterances.some((item) => item.id === message.id)
  const updated = exists
    ? utterances.map((item) =>
        item.id === message.id ? { ...item, ...next, translation: item.translation } : item,
      )
    : [...utterances, next]
  return updated.slice(-MAX_UTTERANCES)
}

function applyServerMessage(state: SessionState, message: ServerMessage): SessionState {
  switch (message.type) {
    case 'started':
      return {
        ...state,
        phase: 'live',
        mode: message.mode,
        role: message.role ?? 'candidate',
        profile: message.profile,
        partnerName: message.partner_name ?? null,
        interviewerName: message.interviewer?.name ?? null,
        utterances: [],
        answer: null,
        answerHistory: [],
      }
    case 'stopped':
      return { ...state, phase: 'idle', sources: SOURCES_OFF }
    case 'profile_changed':
      return { ...state, profile: message.profile }
    case 'source_status':
      return { ...state, sources: { ...state.sources, [message.source]: message.status } }
    case 'transcript':
      return { ...state, utterances: upsertUtterance(state.utterances, message) }
    case 'translation':
      return {
        ...state,
        utterances: state.utterances.map((item) =>
          item.id === message.id ? { ...item, translation: message.text } : item,
        ),
      }
    case 'tag':
      return {
        ...state,
        utterances: state.utterances.map((item) =>
          item.id === message.id
            ? { ...item, speaker: message.speaker, addressee: message.addressee ?? null }
            : item,
        ),
      }
    case 'answer_start':
      return {
        ...state,
        answer: { id: message.id, text: '', status: 'streaming', error: null },
        answerHistory: archiveAnswer(state.answerHistory, state.answer),
      }
    case 'answer_delta':
      if (state.answer?.id !== message.id) return state
      return { ...state, answer: { ...state.answer, text: state.answer.text + message.text } }
    case 'answer_done':
      if (state.answer?.id !== message.id) return state
      return {
        ...state,
        answer: message.is_final
          ? { ...state.answer, status: 'done', isClosing: true }
          : { ...state.answer, status: 'done' },
      }
    case 'answer_translation':
      return {
        ...state,
        answer: state.answer && withTranslation(state.answer, message.id, message.text),
        answerHistory: state.answerHistory.map((item) => withTranslation(item, message.id, message.text)),
      }
    case 'answer_error':
      if (state.answer?.id !== message.id) return state
      return { ...state, answer: { ...state.answer, status: 'error', error: message.message } }
    case 'error':
      return {
        ...state,
        notice: message.message,
        noticeAction: null,
        phase: state.phase === 'starting' ? 'idle' : state.phase,
      }
    default:
      // Tanınmayan mesaj (ör. daha yeni bir backend) durumu bozmamalı.
      return state
  }
}

export function sessionReducer(state: SessionState, action: SessionAction): SessionState {
  switch (action.type) {
    case 'server':
      return applyServerMessage(state, action.message)
    case 'connection':
      if (action.isOpen) return { ...state, connection: 'open' }
      return { ...state, connection: 'connecting', phase: 'idle', sources: SOURCES_OFF }
    case 'starting':
      return { ...state, phase: 'starting', sources: SOURCES_OFF, notice: null, noticeAction: null }
    case 'notice':
      return { ...state, notice: action.message, noticeAction: action.action ?? null }
  }
}
