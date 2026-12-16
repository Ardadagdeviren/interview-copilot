import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { backendCommand, DATA_DIR_ENV } from './backendCommand'

describe('backendCommand', () => {
  it('runs the project virtualenv python in development', () => {
    const command = backendCommand({ isPackaged: false, appPath: '/repo/desktop' })

    expect(command.cwd).toBe(join('/repo', 'backend'))
    expect(command.command).toBe(join('/repo', 'backend', '.venv', 'bin', 'python'))
    expect(command.args).toEqual(['-m', 'app.server'])
    expect(command.env).toEqual({})
  })

  it('runs the bundled backend and points it at the user data folder when packaged', () => {
    const command = backendCommand({
      isPackaged: true,
      resourcesPath: '/App.app/Contents/Resources',
      userDataPath: '/Users/me/Library/Application Support/Interview Copilot',
    })

    expect(command.command).toBe('/App.app/Contents/Resources/backend/copilot-backend/copilot-backend')
    expect(command.args).toEqual([])
    expect(command.env).toEqual({ [DATA_DIR_ENV]: '/Users/me/Library/Application Support/Interview Copilot' })
  })
})
