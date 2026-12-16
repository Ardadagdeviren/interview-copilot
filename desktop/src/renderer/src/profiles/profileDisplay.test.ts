import { describe, expect, it } from 'vitest'
import { filledSectionCount, profileHue, profileInitials } from './profileDisplay'

describe('profileInitials', () => {
  it('uses the first letters of the first two words', () => {
    expect(profileInitials('Arda Dağdeviren Work And Travel')).toBe('AD')
    expect(profileInitials('Hasan Çağrı - Cape Cod')).toBe('HÇ')
  })

  it('skips punctuation-only words', () => {
    expect(profileInitials('Arda - Cape Cod')).toBe('AC')
  })

  it('handles single words and empty names', () => {
    expect(profileInitials('sevilimle')).toBe('S')
    expect(profileInitials('   ')).toBe('?')
  })

  it('uppercases with Turkish rules', () => {
    expect(profileInitials('ilk iş')).toBe('İİ')
  })
})

describe('profileHue', () => {
  it('is stable and within 0-359', () => {
    expect(profileHue(7)).toBe(profileHue(7))
    for (const id of [0, 1, 2, 99, 12345]) {
      expect(profileHue(id)).toBeGreaterThanOrEqual(0)
      expect(profileHue(id)).toBeLessThan(360)
    }
  })

  it('gives neighbouring ids clearly different hues', () => {
    expect(Math.abs(profileHue(1) - profileHue(2))).toBeGreaterThan(30)
  })
})

describe('filledSectionCount', () => {
  it('counts non-blank content sections', () => {
    const profile = { name: 'x', cv: 'cv', job_posting: '  ', company_info: 'c', projects: '' }
    expect(filledSectionCount(profile)).toBe(2)
  })
})
