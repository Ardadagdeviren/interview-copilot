import { describe, expect, it, vi } from 'vitest'
import { createWindowSlot, type ManagedWindow } from './windowSlot'

type FakeWindow = ManagedWindow & { close: () => void; destroyed: boolean }

function fakeWindow(isMinimized = false): FakeWindow {
  const listeners: Array<() => void> = []
  const window: FakeWindow = {
    destroyed: false,
    isDestroyed: () => window.destroyed,
    isMinimized: () => isMinimized,
    restore: vi.fn(),
    show: vi.fn(),
    focus: vi.fn(),
    once: (_event, listener) => listeners.push(listener),
    close: () => {
      window.destroyed = true
      listeners.forEach((listener) => listener())
    },
  }
  return window
}

describe('createWindowSlot', () => {
  it('returns null before any window is opened', () => {
    const slot = createWindowSlot(() => fakeWindow())

    expect(slot.get()).toBeNull()
  })

  it('creates a window on first open and reuses it afterwards', () => {
    const create = vi.fn(() => fakeWindow())
    const slot = createWindowSlot(create)

    const first = slot.open()
    const second = slot.open()

    expect(create).toHaveBeenCalledTimes(1)
    expect(second).toBe(first)
    expect(first.show).toHaveBeenCalledTimes(1)
    expect(first.focus).toHaveBeenCalledTimes(1)
  })

  it('restores a minimized window instead of creating a new one', () => {
    const window = fakeWindow(true)
    const slot = createWindowSlot(() => window)

    slot.open()
    slot.open()

    expect(window.restore).toHaveBeenCalledTimes(1)
  })

  it('forgets a closed window and creates a new one on next open', () => {
    const create = vi.fn(() => fakeWindow())
    const slot = createWindowSlot(create)

    const first = slot.open() as FakeWindow
    first.close()
    const second = slot.open()

    expect(slot.get()).toBe(second)
    expect(second).not.toBe(first)
    expect(create).toHaveBeenCalledTimes(2)
  })

  it('treats a destroyed window as closed even before the closed event', () => {
    const create = vi.fn(() => fakeWindow())
    const slot = createWindowSlot(create)

    const first = slot.open() as FakeWindow
    first.destroyed = true

    expect(slot.get()).toBeNull()
    expect(slot.open()).not.toBe(first)
  })
})
