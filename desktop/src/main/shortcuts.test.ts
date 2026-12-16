import type { BrowserWindow } from 'electron'
import { describe, expect, it, vi } from 'vitest'
import { GLOBAL_ANSWER_SHORTCUT, IPC } from '../shared/constants'
import { registerAnswerShortcut, type ShortcutRegistry, unregisterAnswerShortcut } from './shortcuts'

function fakeRegistry(canRegister = true) {
  const callbacks = new Map<string, () => void>()
  const registry: ShortcutRegistry = {
    register: vi.fn((accelerator: string, callback: () => void) => {
      if (canRegister) callbacks.set(accelerator, callback)
      return canRegister
    }),
    unregister: vi.fn((accelerator: string) => {
      callbacks.delete(accelerator)
    }),
  }
  return { registry, callbacks }
}

function fakeWindow(isDestroyed = false) {
  const send = vi.fn()
  const window = { isDestroyed: () => isDestroyed, webContents: { send } } as unknown as BrowserWindow
  return { window, send }
}

describe('registerAnswerShortcut', () => {
  it('sends the generate-answer event to the overlay when the shortcut fires', () => {
    const { registry, callbacks } = fakeRegistry()
    const { window, send } = fakeWindow()

    expect(registerAnswerShortcut(registry, () => window)).toBe(true)
    callbacks.get(GLOBAL_ANSWER_SHORTCUT)?.()

    expect(send).toHaveBeenCalledWith(IPC.generateAnswerShortcut)
  })

  it('does nothing when the overlay is missing or destroyed', () => {
    const { registry, callbacks } = fakeRegistry()
    const { window, send } = fakeWindow(true)

    registerAnswerShortcut(registry, () => window)
    callbacks.get(GLOBAL_ANSWER_SHORTCUT)?.()
    registerAnswerShortcut(registry, () => null)
    callbacks.get(GLOBAL_ANSWER_SHORTCUT)?.()

    expect(send).not.toHaveBeenCalled()
  })

  it('reports failure when another app owns the shortcut', () => {
    const { registry } = fakeRegistry(false)
    vi.spyOn(console, 'error').mockImplementation(() => undefined)

    expect(registerAnswerShortcut(registry, () => null)).toBe(false)
  })

  it('unregisters the shortcut', () => {
    const { registry, callbacks } = fakeRegistry()
    registerAnswerShortcut(registry, () => null)

    unregisterAnswerShortcut(registry)

    expect(callbacks.has(GLOBAL_ANSWER_SHORTCUT)).toBe(false)
  })
})
