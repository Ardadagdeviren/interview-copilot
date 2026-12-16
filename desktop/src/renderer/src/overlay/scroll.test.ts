import { describe, expect, it } from 'vitest'
import { isNearBottom } from './scroll'

describe('isNearBottom', () => {
  it('is true at the bottom or within the threshold', () => {
    expect(isNearBottom({ scrollTop: 400, clientHeight: 100, scrollHeight: 500 })).toBe(true)
    expect(isNearBottom({ scrollTop: 380, clientHeight: 100, scrollHeight: 500 })).toBe(true)
  })

  it('is false when scrolled up to read older lines', () => {
    expect(isNearBottom({ scrollTop: 100, clientHeight: 100, scrollHeight: 500 })).toBe(false)
  })

  it('is true when content does not overflow', () => {
    expect(isNearBottom({ scrollTop: 0, clientHeight: 300, scrollHeight: 120 })).toBe(true)
  })
})
