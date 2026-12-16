import type { PracticeFeedback, PracticeRole, PracticeServerMessage, Turn } from './protocol'

export type PracticeLine = { id: number; role: PracticeRole; text: string; isFinal: boolean }

export type PracticePhase = 'idle' | 'starting' | 'live' | 'ended'

export type FeedbackStatus = 'idle' | 'loading' | 'ready'

export type PracticeState = {
  isConnected: boolean
  phase: PracticePhase
  turn: Turn | null
  interviewerName: string | null
  lines: readonly PracticeLine[]
  error: string | null
  feedbackStatus: FeedbackStatus
  feedback: PracticeFeedback | null
}

export type PracticeAction =
  | { type: 'server'; message: PracticeServerMessage }
  | { type: 'connection'; isOpen: boolean }
  | { type: 'starting' }
  | { type: 'feedback_requested' }
  | { type: 'error'; message: string | null }

export const initialPracticeState: PracticeState = {
  isConnected: false,
  phase: 'idle',
  turn: null,
  interviewerName: null,
  lines: [],
  error: null,
  feedbackStatus: 'idle',
  feedback: null,
}

/** Geri bildirim için adayın en az bir bitmiş cevabı olmalı. */
export function hasCandidateAnswer(state: PracticeState): boolean {
  return state.lines.some((line) => line.role === 'candidate' && line.isFinal && line.text.trim() !== '')
}

function upsertLine(lines: readonly PracticeLine[], next: PracticeLine): readonly PracticeLine[] {
  const index = lines.findIndex((line) => line.id === next.id)
  // Boş, bitmemiş satır gösterilmez (ör. mülakatçı henüz konuşmadı).
  if (index === -1) return next.text ? [...lines, next] : lines
  return lines.map((line, position) => (position === index ? next : line))
}

function applyServer(state: PracticeState, message: PracticeServerMessage): PracticeState {
  switch (message.type) {
    case 'practice_started':
      return {
        ...state,
        phase: 'live',
        turn: 'interviewer',
        interviewerName: message.interviewer.name,
        lines: [],
        error: null,
        feedbackStatus: 'idle',
        feedback: null,
      }
    case 'practice_state':
      return state.phase === 'live' ? { ...state, turn: message.state } : state
    case 'practice_line':
      return {
        ...state,
        lines: upsertLine(state.lines, {
          id: message.id,
          role: message.role,
          text: message.text,
          isFinal: message.is_final,
        }),
      }
    case 'practice_ended':
      return { ...state, phase: 'ended', turn: null }
    case 'practice_stopped':
      return { ...state, phase: state.phase === 'ended' ? 'ended' : 'idle', turn: null }
    case 'practice_feedback':
      return { ...state, feedbackStatus: 'ready', feedback: message.feedback }
    case 'practice_feedback_failed':
      return { ...state, feedbackStatus: 'idle', feedback: null, error: message.message }
    case 'error':
      // Başlatma başarısızsa boşta kalınır; canlı mülakatta hata yalnızca gösterilir.
      return { ...state, phase: state.phase === 'starting' ? 'idle' : state.phase, error: message.message }
    default:
      // Tanınmayan mesaj (ör. daha yeni bir backend) durumu bozmamalı.
      return state
  }
}

export function practiceReducer(state: PracticeState, action: PracticeAction): PracticeState {
  switch (action.type) {
    case 'server':
      return applyServer(state, action.message)
    case 'connection':
      return action.isOpen
        ? { ...state, isConnected: true }
        : { ...state, isConnected: false, phase: state.phase === 'ended' ? 'ended' : 'idle', turn: null }
    case 'starting':
      return { ...state, phase: 'starting', error: null }
    case 'feedback_requested':
      return { ...state, feedbackStatus: 'loading', feedback: null, error: null }
    case 'error':
      return { ...state, error: action.message }
  }
}
