import { describe, expect, it } from 'vitest'
import { isPermissionAllowed } from './permissions'

describe('isPermissionAllowed', () => {
  it('allows microphone access', () => {
    expect(isPermissionAllowed('media')).toBe(true)
  })

  it('allows display capture so system audio loopback works', () => {
    expect(isPermissionAllowed('display-capture')).toBe(true)
  })

  it('denies unrelated permissions', () => {
    expect(isPermissionAllowed('geolocation')).toBe(false)
    expect(isPermissionAllowed('notifications')).toBe(false)
  })
})
