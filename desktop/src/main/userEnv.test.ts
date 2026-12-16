import { join } from 'node:path'
import { describe, expect, it, vi } from 'vitest'
import { type EnvFileDeps, ensureEnvFile } from './userEnv'

function deps(existing: readonly string[]): EnvFileDeps {
  return {
    exists: (path) => existing.includes(path),
    makeDir: vi.fn(),
    copy: vi.fn(),
  }
}

describe('ensureEnvFile', () => {
  const userData = '/Users/me/Library/Application Support/Interview Copilot'
  const envPath = join(userData, '.env')

  it('leaves an existing env file untouched', () => {
    const fake = deps([envPath])

    const result = ensureEnvFile(userData, '/Resources/env.example', fake)

    expect(result).toEqual({ status: 'existing', path: envPath })
    expect(fake.copy).not.toHaveBeenCalled()
  })

  it('copies the template into the user data folder when no env file exists', () => {
    const fake = deps([])

    const result = ensureEnvFile(userData, '/Resources/env.example', fake)

    expect(result).toEqual({ status: 'created', path: envPath })
    expect(fake.makeDir).toHaveBeenCalledWith(userData)
    expect(fake.copy).toHaveBeenCalledWith('/Resources/env.example', envPath)
  })
})
