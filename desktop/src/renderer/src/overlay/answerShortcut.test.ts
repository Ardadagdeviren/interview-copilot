import { describe, expect, test } from 'vitest'
import { globalShortcutLabel, isGenerateAnswerKey } from './answerShortcut'

const space = { code: 'Space', repeat: false, metaKey: false, ctrlKey: false, altKey: false, shiftKey: false }

describe('isGenerateAnswerKey', () => {
  test('accepts a plain Space press on a button or the page', () => {
    expect(isGenerateAnswerKey({ ...space, targetTag: 'BUTTON' })).toBe(true)
    expect(isGenerateAnswerKey({ ...space, targetTag: 'BODY' })).toBe(true)
  })

  test('ignores Space while typing or choosing in a form field', () => {
    for (const targetTag of ['INPUT', 'TEXTAREA', 'SELECT']) {
      expect(isGenerateAnswerKey({ ...space, targetTag })).toBe(false)
    }
  })

  test('ignores held keys, modifiers and other keys', () => {
    expect(isGenerateAnswerKey({ ...space, targetTag: 'BODY', repeat: true })).toBe(false)
    expect(isGenerateAnswerKey({ ...space, targetTag: 'BODY', metaKey: true })).toBe(false)
    expect(isGenerateAnswerKey({ ...space, targetTag: 'BODY', shiftKey: true })).toBe(false)
    expect(isGenerateAnswerKey({ ...space, targetTag: 'BODY', code: 'Enter' })).toBe(false)
  })
})

describe('globalShortcutLabel', () => {
  test('uses Mac symbols on macOS and Ctrl elsewhere', () => {
    expect(globalShortcutLabel('MacIntel')).toBe('⌘⇧Space')
    expect(globalShortcutLabel('Win32')).toBe('Ctrl+Shift+Space')
  })
})
