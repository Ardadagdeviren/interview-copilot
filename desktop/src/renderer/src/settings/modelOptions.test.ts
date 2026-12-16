import { expect, test } from 'vitest'
import { buildModelOptions, modelLabel, RECOMMENDED_MODEL } from './modelOptions'

test('merges available and selected models without duplicates, recommended first then sorted', () => {
  expect(buildModelOptions(['claude-opus-5-5', 'claude-haiku-5-5'], ['claude-opus-5-5', 'custom-model'])).toEqual([
    'claude-haiku-5-5',
    'claude-opus-5-5',
    'custom-model',
  ])
})

test('puts the recommended model first even when it does not sort first', () => {
  expect(buildModelOptions(['a-model', RECOMMENDED_MODEL, 'z-model'], [])).toEqual([
    RECOMMENDED_MODEL,
    'a-model',
    'z-model',
  ])
})

test('keeps selected models when the list could not be loaded', () => {
  expect(buildModelOptions([], ['claude-opus-5-5'])).toEqual(['claude-opus-5-5'])
})

test('marks only the recommended model in its label', () => {
  expect(modelLabel(RECOMMENDED_MODEL)).toBe(`${RECOMMENDED_MODEL} (önerilen)`)
  expect(modelLabel('claude-opus-5-5')).toBe('claude-opus-5-5')
})
