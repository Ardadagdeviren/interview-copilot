export type PracticeRole = 'interviewer' | 'candidate'
export type Turn = 'interviewer' | 'candidate'

export type AnswerFeedback = {
  question: string
  answer: string
  comment: string
  better_answer: string
}

export type LanguageIssue = {
  said: string
  correct: string
  explanation: string
}

export type BetterPhrase = {
  said: string
  better: string
}

export type HireDecision = 'hire' | 'maybe' | 'no_hire'

export type PracticeFeedback = {
  overall_score: number
  hire_decision: HireDecision
  hire_reason: string
  summary: string
  strengths: readonly string[]
  improvements: readonly string[]
  language_issues: readonly LanguageIssue[]
  better_phrases: readonly BetterPhrase[]
  answers: readonly AnswerFeedback[]
}

export type PracticeServerMessage =
  | { type: 'practice_started'; interviewer: { id: number; name: string } }
  | { type: 'practice_state'; state: Turn }
  | { type: 'practice_line'; id: number; role: PracticeRole; text: string; is_final: boolean }
  | { type: 'practice_ended' }
  | { type: 'practice_stopped' }
  | { type: 'practice_feedback'; feedback: PracticeFeedback }
  | { type: 'practice_feedback_failed'; message: string }
  | { type: 'error'; message: string }

const PRACTICE_SERVER_MESSAGE_TYPE_MAP: Record<PracticeServerMessage['type'], true> = {
  practice_started: true,
  practice_state: true,
  practice_line: true,
  practice_ended: true,
  practice_stopped: true,
  practice_feedback: true,
  practice_feedback_failed: true,
  error: true,
}

/** Deneme ekranının tanıdığı sunucu mesajı tipleri; bilinmeyenler yok sayılır. */
export const PRACTICE_SERVER_MESSAGE_TYPES: ReadonlySet<string> = new Set(
  Object.keys(PRACTICE_SERVER_MESSAGE_TYPE_MAP),
)

export type PracticeClientMessage =
  | { type: 'practice_start'; interviewer_id: number; candidate_profile_id: number | null }
  | { type: 'practice_stop' }
  | { type: 'done_speaking' }
  | { type: 'source_lost' }
  | { type: 'request_feedback' }
