import { describe, expect, it } from 'vitest'
import { EMPTY_PROFILE } from '../api/profiles'
import { isDraftDirty } from './draft'

describe('isDraftDirty', () => {
  it('is clean when nothing changed', () => {
    expect(isDraftDirty(EMPTY_PROFILE, { ...EMPTY_PROFILE })).toBe(false)
  })

  it('is dirty when any field changed', () => {
    expect(isDraftDirty(EMPTY_PROFILE, { ...EMPTY_PROFILE, cv: 'Senior dev' })).toBe(true)
    expect(isDraftDirty(EMPTY_PROFILE, { ...EMPTY_PROFILE, name: 'X' })).toBe(true)
  })

  it('ignores server fields such as id and timestamps', () => {
    const saved = { ...EMPTY_PROFILE, id: 1, created_at: 'a', updated_at: 'b' }
    expect(isDraftDirty(saved, { ...EMPTY_PROFILE })).toBe(false)
  })
})
