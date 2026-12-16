import { describe, expect, test } from 'vitest'
import { EMPTY_INTERVIEWER } from '../api/interviewers'
import { clampQuestionCount, isInterviewerDirty, toInterviewerInput } from './interviewerDraft'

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
