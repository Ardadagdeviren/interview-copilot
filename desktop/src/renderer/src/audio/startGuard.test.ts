import { describe, expect, test } from 'vitest'
import { createStartGuard } from './startGuard'

describe('createStartGuard', () => {
  test('a start stays current until something else happens', () => {
    const guard = createStartGuard()

    const token = guard.begin()

    expect(guard.isCurrent(token)).toBe(true)
  })

  test('stop, disconnect or unmount invalidates a pending start', () => {
    const guard = createStartGuard()
    const token = guard.begin()

    guard.invalidate()

    expect(guard.isCurrent(token)).toBe(false)
  })

  test('a newer start supersedes the older one', () => {
    const guard = createStartGuard()
    const older = guard.begin()

    const newer = guard.begin()

    expect(guard.isCurrent(older)).toBe(false)
    expect(guard.isCurrent(newer)).toBe(true)
  })
})
