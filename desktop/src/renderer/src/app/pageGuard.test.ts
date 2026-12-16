import { describe, expect, it, vi } from 'vitest'
import { canLeavePage, createPageGuard } from './pageGuard'

describe('createPageGuard', () => {
  it('reports no unsaved changes when nothing is registered', () => {
    const guard = createPageGuard()

    expect(guard.hasUnsavedChanges('profiles')).toBe(false)
  })

  it('reports unsaved changes only for the page whose check is dirty', () => {
    const guard = createPageGuard()
    guard.register('profiles', () => true)
    guard.register('practice', () => false)

    expect(guard.hasUnsavedChanges('profiles')).toBe(true)
    expect(guard.hasUnsavedChanges('practice')).toBe(false)
    expect(guard.hasUnsavedChanges('settings')).toBe(false)
  })

  it('stops reporting a page once its check is unregistered', () => {
    const guard = createPageGuard()
    const unregister = guard.register('profiles', () => true)

    unregister()

    expect(guard.hasUnsavedChanges('profiles')).toBe(false)
  })

  it('keeps a newer check when an older registration is removed', () => {
    const guard = createPageGuard()
    const unregisterOld = guard.register('profiles', () => false)
    guard.register('profiles', () => true)

    unregisterOld()

    expect(guard.hasUnsavedChanges('profiles')).toBe(true)
  })
})

describe('canLeavePage', () => {
  it('allows leaving a clean page without asking', () => {
    const guard = createPageGuard()
    const confirm = vi.fn(() => false)

    expect(canLeavePage(guard, 'profiles', confirm)).toBe(true)
    expect(confirm).not.toHaveBeenCalled()
  })

  it('asks before leaving a dirty page and follows the answer', () => {
    const guard = createPageGuard()
    guard.register('profiles', () => true)

    expect(canLeavePage(guard, 'profiles', () => false)).toBe(false)
    expect(canLeavePage(guard, 'profiles', () => true)).toBe(true)
  })
})
