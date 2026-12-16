import { describe, expect, test } from 'vitest'
import { parseTypedMessage } from './parseMessage'

const KNOWN = new Set(['hello', 'bye'])

describe('parseTypedMessage', () => {
  test('returns a message whose type is known', () => {
    expect(parseTypedMessage('{"type":"hello","n":1}', KNOWN)).toEqual({ type: 'hello', n: 1 })
  })

  test('returns null for an unknown type', () => {
    expect(parseTypedMessage('{"type":"surprise"}', KNOWN)).toBeNull()
  })

  test('returns null when type is not a string', () => {
    expect(parseTypedMessage('{"type":42}', KNOWN)).toBeNull()
  })

  test('returns null for non-object JSON and arrays', () => {
    expect(parseTypedMessage('"hello"', KNOWN)).toBeNull()
    expect(parseTypedMessage('null', KNOWN)).toBeNull()
    expect(parseTypedMessage('[{"type":"hello"}]', KNOWN)).toBeNull()
  })

  test('returns null for invalid JSON and non-string frames', () => {
    expect(parseTypedMessage('{not json', KNOWN)).toBeNull()
    expect(parseTypedMessage(new ArrayBuffer(2), KNOWN)).toBeNull()
  })
})
