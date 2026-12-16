import { describe, expect, it, vi } from 'vitest'
import { ensureProxy, type ProxyDeps } from './proxy'

function makeDeps(overrides: Partial<ProxyDeps> = {}): ProxyDeps {
  return {
    isUp: vi.fn(async () => false),
    isInstalled: vi.fn(() => true),
    launch: vi.fn(async () => undefined),
    sleep: vi.fn(async () => undefined),
    timeoutMs: 1_000,
    pollMs: 250,
    ...overrides,
  }
}

describe('ensureProxy', () => {
  it('does nothing when the proxy already answers', async () => {
    const deps = makeDeps({ isUp: vi.fn(async () => true) })

    expect(await ensureProxy(deps)).toBe('already-running')
    expect(deps.launch).not.toHaveBeenCalled()
  })

  it('reports a missing app without trying to open it', async () => {
    const deps = makeDeps({ isInstalled: vi.fn(() => false) })

    expect(await ensureProxy(deps)).toBe('not-installed')
    expect(deps.launch).not.toHaveBeenCalled()
  })

  it('opens the app and waits until the proxy answers', async () => {
    const answers = [false, false, true]
    const deps = makeDeps({ isUp: vi.fn(async () => answers.shift() ?? true) })

    expect(await ensureProxy(deps)).toBe('started')
    expect(deps.launch).toHaveBeenCalledTimes(1)
  })

  it('gives up once the wait runs out', async () => {
    const deps = makeDeps()

    expect(await ensureProxy(deps)).toBe('timeout')
    expect(deps.sleep).toHaveBeenCalledTimes(4)
  })

  it('reports a failed launch instead of throwing', async () => {
    const deps = makeDeps({ launch: vi.fn(async () => Promise.reject(new Error('no'))) })

    expect(await ensureProxy(deps)).toBe('launch-failed')
  })
})
