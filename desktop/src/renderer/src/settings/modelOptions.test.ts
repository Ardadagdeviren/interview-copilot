import { expect, test } from 'vitest'
import { buildModelOptions } from './modelOptions'

test('merges available and selected models without duplicates, sorted', () => {
  expect(buildModelOptions(['claude-opus-5-5', 'claude-haiku-5-5'], ['claude-opus-5-5', 'custom-model'])).toEqual([
    'claude-haiku-5-5',
    'claude-opus-5-5',
    'custom-model',
  ])
})

test('keeps selected models when the list could not be loaded', () => {
  expect(buildModelOptions([], ['claude-opus-5-5'])).toEqual(['claude-opus-5-5'])
})
