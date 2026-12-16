import { expect, test } from 'vitest'
import { MODEL_OPTIONS, modelLabel, RECOMMENDED_MODEL } from './modelOptions'

test('offers only Haiku, Sonnet and Opus 5.5 with the recommended model first', () => {
  expect(MODEL_OPTIONS).toEqual(['claude-haiku-5-5', 'claude-sonnet-5-5', 'claude-opus-5-5'])
  expect(MODEL_OPTIONS[0]).toBe(RECOMMENDED_MODEL)
})

test('marks only the recommended model in its label', () => {
  expect(modelLabel(RECOMMENDED_MODEL)).toBe(`${RECOMMENDED_MODEL} (önerilen)`)
  expect(modelLabel('claude-opus-5-5')).toBe('claude-opus-5-5')
})
