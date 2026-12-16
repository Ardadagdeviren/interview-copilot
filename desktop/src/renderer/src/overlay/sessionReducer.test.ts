import { describe, expect, test } from 'vitest'
import type { ServerMessage } from '../ws/protocol'
import { initialSessionState, sessionReducer, type SessionState } from './sessionReducer'

const apply = (state: SessionState, ...messages: ServerMessage[]): SessionState =>
  messages.reduce((current, message) => sessionReducer(current, { type: 'server', message }), state)

const live = apply(initialSessionState, {
  type: 'started',
  mode: 'dual',
  profile: { id: 1, name: 'P' },
})

describe('sessionReducer', () => {
  test('started moves to live phase with profile', () => {
    expect(live.phase).toBe('live')
    expect(live.profile).toEqual({ id: 1, name: 'P' })
  })

  test('final transcript replaces interim with the same id and keeps translation', () => {
    const state = apply(
      live,
      { type: 'transcript', id: 1, source: 'system', role: 'them', text: 'Tell', is_final: false },
      { type: 'translation', id: 1, text: 'Anlat' },
      { type: 'transcript', id: 1, source: 'system', role: 'them', text: 'Tell me', is_final: true },
    )

    expect(state.utterances).toEqual([
      { id: 1, role: 'them', text: 'Tell me', isFinal: true, translation: 'Anlat' },
    ])
  })

  test('one lost source leaves the other listening and the session live', () => {
    const state = apply(
      live,
      { type: 'source_status', source: 'mic', status: 'listening' },
      { type: 'source_status', source: 'system', status: 'listening' },
      { type: 'source_status', source: 'mic', status: 'lost', reason: 'x' },
    )

    expect(state.sources).toEqual({ mic: 'lost', system: 'listening' })
    expect(state.phase).toBe('live')
  })

  test('answer deltas accumulate and stale ids are ignored', () => {
    const state = apply(
      live,
      { type: 'answer_start', id: 2 },
      { type: 'answer_delta', id: 2, text: '- a' },
      { type: 'answer_delta', id: 1, text: 'stale' },
      { type: 'answer_delta', id: 2, text: 'b' },
      { type: 'answer_done', id: 2 },
    )

    expect(state.answer).toEqual({ id: 2, text: '- ab', status: 'done', error: null })
  })

  test('answer error is kept on the answer', () => {
    const state = apply(live, { type: 'answer_start', id: 1 }, { type: 'answer_error', id: 1, message: 'hata' })

    expect(state.answer?.status).toBe('error')
    expect(state.answer?.error).toBe('hata')
  })

  test('error while starting returns to idle and shows notice', () => {
    const starting = sessionReducer(initialSessionState, { type: 'starting' })

    const state = apply(starting, { type: 'error', message: 'Profil yok' })

    expect(state.phase).toBe('idle')
    expect(state.notice).toBe('Profil yok')
  })

  test('connection loss resets the session', () => {
    const state = sessionReducer(live, { type: 'connection', isOpen: false })

    expect(state.phase).toBe('idle')
    expect(state.connection).toBe('connecting')
    expect(state.sources).toEqual({ mic: 'off', system: 'off' })
  })

  test('stopped turns sources off and does not mutate previous state', () => {
    const before = apply(live, { type: 'source_status', source: 'mic', status: 'listening' })

    const after = apply(before, { type: 'stopped' })

    expect(after.sources.mic).toBe('off')
    expect(before.sources.mic).toBe('listening')
  })

  test('a new answer moves the previous one into history, newest last', () => {
    const answer = (id: number, text: string): ServerMessage[] => [
      { type: 'answer_start', id },
      { type: 'answer_delta', id, text },
      { type: 'answer_done', id },
    ]
    const state = apply(live, ...answer(1, 'first'), ...answer(2, 'second'), { type: 'answer_start', id: 3 })

    expect(state.answerHistory.map((item) => item.text)).toEqual(['first', 'second'])
    expect(state.answer?.id).toBe(3)
  })

  test('history skips empty answers and keeps only the latest ones', () => {
    const messages: ServerMessage[] = [{ type: 'answer_start', id: 0 }]
    for (let id = 1; id <= 8; id += 1) {
      messages.push({ type: 'answer_start', id }, { type: 'answer_delta', id, text: `a${id}` })
    }
    messages.push({ type: 'answer_start', id: 9 })
    const state = apply(live, ...messages)

    expect(state.answerHistory.map((item) => item.text)).toEqual(['a4', 'a5', 'a6', 'a7', 'a8'])
  })

  test('starting a new interview clears answer history', () => {
    const withHistory = apply(
      live,
      { type: 'answer_start', id: 1 },
      { type: 'answer_delta', id: 1, text: 'x' },
      { type: 'answer_start', id: 2 },
    )
    const restarted = apply(withHistory, { type: 'started', mode: 'dual', profile: { id: 1, name: 'P' } })

    expect(restarted.answerHistory).toEqual([])
  })

  test('started stores the partner name for a joint interview', () => {
    const state = apply(initialSessionState, {
      type: 'started',
      mode: 'dual',
      profile: { id: 1, name: 'Alex - Park' },
      partner_name: 'Mehmet Özgür',
    })

    expect(state.partnerName).toBe('Mehmet Özgür')
    expect(live.partnerName).toBeNull()
  })

  test('tag marks partner speech and keeps it through later transcript updates', () => {
    const state = apply(
      live,
      { type: 'transcript', id: 1, source: 'system', role: 'them', text: 'I love', is_final: false },
      { type: 'tag', id: 1, speaker: 'partner' },
      { type: 'transcript', id: 1, source: 'system', role: 'them', text: 'I love the sea', is_final: true },
    )

    expect(state.utterances[0]).toMatchObject({ text: 'I love the sea', speaker: 'partner', addressee: null })
  })

  test('tag stores who the interviewer addressed', () => {
    const state = apply(
      live,
      { type: 'transcript', id: 1, source: 'system', role: 'them', text: 'Ozgur, why?', is_final: true },
      { type: 'tag', id: 1, speaker: 'interviewer', addressee: 'partner' },
    )

    expect(state.utterances[0]).toMatchObject({ speaker: 'interviewer', addressee: 'partner' })
  })

  test('started in interviewer role keeps the role and interviewer name', () => {
    const state = apply(initialSessionState, {
      type: 'started',
      mode: 'dual',
      role: 'interviewer',
      profile: null,
      interviewer: { id: 4, name: 'Emily' },
    })

    expect(state.role).toBe('interviewer')
    expect(state.interviewerName).toBe('Emily')
    expect(state.profile).toBeNull()
  })

  test('started without a role defaults to candidate', () => {
    expect(live.role).toBe('candidate')
    expect(live.interviewerName).toBeNull()
  })

  test('line translation and closing flag are kept on the answer', () => {
    const state = apply(
      live,
      { type: 'answer_start', id: 3 },
      { type: 'answer_delta', id: 3, text: 'Thanks, bye!' },
      { type: 'answer_done', id: 3, is_final: true },
      { type: 'answer_translation', id: 3, text: 'Teşekkürler, hoşça kal!' },
      { type: 'answer_translation', id: 9, text: 'stale' },
    )

    expect(state.answer).toEqual({
      id: 3,
      text: 'Thanks, bye!',
      status: 'done',
      error: null,
      isClosing: true,
      translation: 'Teşekkürler, hoşça kal!',
    })
  })

  test('translation of an archived line updates the history', () => {
    const state = apply(
      live,
      { type: 'answer_start', id: 1 },
      { type: 'answer_delta', id: 1, text: 'Hi!' },
      { type: 'answer_done', id: 1, is_final: false },
      { type: 'answer_start', id: 2 },
      { type: 'answer_translation', id: 1, text: 'Merhaba!' },
    )

    expect(state.answerHistory[0].translation).toBe('Merhaba!')
  })
})

describe('sessionReducer unknown messages', () => {
  test('keeps the state unchanged for an unknown server message type', () => {
    const unknown = { type: 'from_the_future' } as unknown as ServerMessage

    expect(sessionReducer(live, { type: 'server', message: unknown })).toBe(live)
  })
})
