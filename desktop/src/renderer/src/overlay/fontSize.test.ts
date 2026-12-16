import { describe, expect, it } from 'vitest'
import { DEFAULT_FONT_SIZE, MAX_FONT_SIZE, MIN_FONT_SIZE, parseFontSize, stepFontSize } from './fontSize'

describe('stepFontSize', () => {
  it('moves by the given step', () => {
    expect(stepFontSize(15, 1)).toBe(16)
    expect(stepFontSize(15, -1)).toBe(14)
  })

  it('stays within the limits', () => {
    expect(stepFontSize(MAX_FONT_SIZE, 1)).toBe(MAX_FONT_SIZE)
    expect(stepFontSize(MIN_FONT_SIZE, -1)).toBe(MIN_FONT_SIZE)
  })
})

describe('parseFontSize', () => {
  it('falls back to the default for missing or invalid values', () => {
    expect(parseFontSize(null)).toBe(DEFAULT_FONT_SIZE)
    expect(parseFontSize('abc')).toBe(DEFAULT_FONT_SIZE)
    expect(parseFontSize('15.5')).toBe(DEFAULT_FONT_SIZE)
  })

  it('clamps stored values into range', () => {
    expect(parseFontSize('18')).toBe(18)
    expect(parseFontSize('99')).toBe(MAX_FONT_SIZE)
  })
})
