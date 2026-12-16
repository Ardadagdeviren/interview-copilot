import { describe, expect, test } from 'vitest'
import { EMPTY_INTERVIEWER } from '../api/interviewers'
import {
  clampQuestionCount,
  interviewerAvatarName,
  interviewerMeta,
  isInterviewerDirty,
  toInterviewerInput,
} from './interviewerDraft'

describe('isInterviewerDirty', () => {
  test('is clean when nothing changed', () => {
    expect(isInterviewerDirty(EMPTY_INTERVIEWER, { ...EMPTY_INTERVIEWER })).toBe(false)
  })

  test('is dirty when text, choice or number fields change', () => {
    expect(isInterviewerDirty(EMPTY_INTERVIEWER, { ...EMPTY_INTERVIEWER, notes: 'x' })).toBe(true)
    expect(isInterviewerDirty(EMPTY_INTERVIEWER, { ...EMPTY_INTERVIEWER, style: 'formal' })).toBe(true)
    expect(isInterviewerDirty(EMPTY_INTERVIEWER, { ...EMPTY_INTERVIEWER, question_count: 5 })).toBe(true)
  })
})

describe('clampQuestionCount', () => {
  test('keeps values within the allowed range', () => {
    expect(clampQuestionCount('6', 8)).toBe(6)
    expect(clampQuestionCount('1', 8)).toBe(3)
    expect(clampQuestionCount('99', 8)).toBe(20)
  })

  test('falls back when the input is not a number', () => {
    expect(clampQuestionCount('', 8)).toBe(8)
    expect(clampQuestionCount('abc', 5)).toBe(5)
  })
})

test('toInterviewerInput drops server fields', () => {
  const saved = { ...EMPTY_INTERVIEWER, id: 1, created_at: 'a', updated_at: 'b' }

  expect(toInterviewerInput(saved)).toEqual(EMPTY_INTERVIEWER)
})

describe('interviewerMeta', () => {
  test('shows style and question count', () => {
    expect(interviewerMeta({ ...EMPTY_INTERVIEWER, style: 'formal', question_count: 12 })).toBe('Resmi · 12 soru')
  })

  test('adds company when it is filled', () => {
    expect(interviewerMeta({ ...EMPTY_INTERVIEWER, company: '  Crabby George ' })).toBe('Crabby George · Samimi · 8 soru')
  })
})

describe('interviewerAvatarName', () => {
  test('uses the part before the dash for initials', () => {
    expect(interviewerAvatarName('Emily - Cape Cod Inflatable Park')).toBe('Emily')
  })

  test('keeps names without a dash as they are', () => {
    expect(interviewerAvatarName('Test Sarah')).toBe('Test Sarah')
  })
})
