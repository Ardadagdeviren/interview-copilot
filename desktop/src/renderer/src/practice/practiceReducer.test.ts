import { describe, expect, test } from 'vitest'
import { hasCandidateAnswer, initialPracticeState, type PracticeState, practiceReducer } from './practiceReducer'
import type { PracticeFeedback, PracticeServerMessage } from './protocol'

const apply = (state: PracticeState, ...messages: PracticeServerMessage[]): PracticeState =>
  messages.reduce((current, message) => practiceReducer(current, { type: 'server', message }), state)

const live = apply(practiceReducer(initialPracticeState, { type: 'starting' }), {
  type: 'practice_started',
  interviewer: { id: 1, name: 'Sarah' },
})

const FEEDBACK: PracticeFeedback = {
  overall_score: 7,
  hire_decision: 'hire',
  hire_reason: 'İstekli.',
  summary: 'İyi.',
  strengths: ['Net'],
  improvements: ['Örnek ver'],
  language_issues: [],
  better_phrases: [],
  answers: [{ question: 'Why?', answer: 'Because.', comment: 'Kısa.', better_answer: 'Because I...' }],
}

describe('practiceReducer', () => {
  test('started moves to live with the interviewer speaking first', () => {
    expect(live.phase).toBe('live')
    expect(live.turn).toBe('interviewer')
    expect(live.interviewerName).toBe('Sarah')
  })

  test('lines with the same id are updated in place', () => {
    const state = apply(
      live,
      { type: 'practice_line', id: 1, role: 'interviewer', text: 'Hi.', is_final: false },
      { type: 'practice_line', id: 1, role: 'interviewer', text: 'Hi. How are you?', is_final: true },
      { type: 'practice_line', id: 2, role: 'candidate', text: 'Good', is_final: false },
    )

    expect(state.lines).toEqual([
      { id: 1, role: 'interviewer', text: 'Hi. How are you?', isFinal: true },
      { id: 2, role: 'candidate', text: 'Good', isFinal: false },
    ])
  })

  test('empty new lines are not shown', () => {
    const state = apply(live, { type: 'practice_line', id: 3, role: 'interviewer', text: '', is_final: true })

    expect(state.lines).toEqual([])
  })

  test('turn changes only while live', () => {
    expect(apply(live, { type: 'practice_state', state: 'candidate' }).turn).toBe('candidate')
    expect(apply(initialPracticeState, { type: 'practice_state', state: 'candidate' }).turn).toBeNull()
  })

  test('ended interview stays ended after the stop message', () => {
    const state = apply(live, { type: 'practice_ended' }, { type: 'practice_stopped' })

    expect(state.phase).toBe('ended')
    expect(state.turn).toBeNull()
  })

  test('error during start returns to idle but keeps a live interview running', () => {
    const starting = practiceReducer(initialPracticeState, { type: 'starting' })

    expect(apply(starting, { type: 'error', message: 'x' })).toMatchObject({ phase: 'idle', error: 'x' })
    expect(apply(live, { type: 'error', message: 'y' })).toMatchObject({ phase: 'live', error: 'y' })
  })

  test('lost connection ends a live interview and reconnect keeps the transcript', () => {
    const withLine = apply(live, {
      type: 'practice_line',
      id: 1,
      role: 'interviewer',
      text: 'Hi.',
      is_final: true,
    })
    const closed = practiceReducer(withLine, { type: 'connection', isOpen: false })

    expect(closed).toMatchObject({ isConnected: false, phase: 'idle', turn: null })
    expect(practiceReducer(closed, { type: 'connection', isOpen: true }).lines).toHaveLength(1)
  })

  test('dismissing the error clears it', () => {
    const withError = apply(live, { type: 'error', message: 'x' })

    expect(practiceReducer(withError, { type: 'error', message: null }).error).toBeNull()
  })

  test('feedback goes from loading to ready', () => {
    const ended = apply(live, { type: 'practice_ended' })
    const loading = practiceReducer(ended, { type: 'feedback_requested' })

    expect(loading.feedbackStatus).toBe('loading')
    const ready = apply(loading, { type: 'practice_feedback', feedback: FEEDBACK })
    expect(ready).toMatchObject({ feedbackStatus: 'ready', feedback: FEEDBACK })
  })

  test('failed feedback stops loading and shows the reason', () => {
    const loading = practiceReducer(live, { type: 'feedback_requested' })
    const failed = apply(loading, { type: 'practice_feedback_failed', message: 'olmadı' })

    expect(failed).toMatchObject({ feedbackStatus: 'idle', feedback: null, error: 'olmadı' })
  })

  test('a new interview clears the previous feedback', () => {
    const ready = apply(live, { type: 'practice_feedback', feedback: FEEDBACK })
    const restarted = apply(ready, { type: 'practice_started', interviewer: { id: 1, name: 'Sarah' } })

    expect(restarted).toMatchObject({ feedbackStatus: 'idle', feedback: null })
  })

  test('only final candidate lines count as answers', () => {
    expect(hasCandidateAnswer(live)).toBe(false)
    const withAnswer = apply(live, { type: 'practice_line', id: 2, role: 'candidate', text: 'Yes.', is_final: true })
    expect(hasCandidateAnswer(withAnswer)).toBe(true)
  })
})

describe('practiceReducer unknown messages', () => {
  test('keeps the state unchanged for an unknown server message type', () => {
    const unknown = { type: 'from_the_future' } as unknown as PracticeServerMessage

    expect(practiceReducer(live, { type: 'server', message: unknown })).toBe(live)
  })
})
