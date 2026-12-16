import { type ChildProcess, spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { app } from 'electron'
import { BACKEND_HOST, BACKEND_HTTP_URL, BACKEND_PORT } from '../shared/constants'
import { type BackendCommand, backendCommand } from './backendCommand'
import { isOurBackend, isPortFree } from './backendProbe'

const HEALTH_URL = `${BACKEND_HTTP_URL}/api/health`
const HEALTH_TIMEOUT_MS = 1_000

export type BackendHandle = { stop: () => void }

const NOOP_HANDLE: BackendHandle = { stop: () => undefined }

async function isBackendRunning(): Promise<boolean> {
  try {
    const response = await fetch(HEALTH_URL, { signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS) })
    if (!response.ok) return false
    return isOurBackend(await response.json())
  } catch {
    return false
  }
}

function currentBackendCommand(): BackendCommand {
  if (!app.isPackaged) return backendCommand({ isPackaged: false, appPath: app.getAppPath() })
  return backendCommand({
    isPackaged: true,
    resourcesPath: process.resourcesPath,
    userDataPath: app.getPath('userData'),
  })
}

/** Backend zaten çalışmıyorsa başlatır. Başlatılamazsa hata fırlatır. */
export async function startBackend(): Promise<BackendHandle> {
  if (await isBackendRunning()) return NOOP_HANDLE
  if (!(await isPortFree(BACKEND_HOST, BACKEND_PORT))) {
    throw new Error(
      `${BACKEND_PORT} portunu başka bir program kullanıyor, backend açılamadı. ` +
        `Hangi program olduğunu görmek için terminalde: lsof -i :${BACKEND_PORT}`,
    )
  }

  const { command, args, cwd, env, missingHint } = currentBackendCommand()
  if (!existsSync(command)) {
    throw new Error(`Backend bulunamadı (${command}). ${missingHint}`)
  }

  const child: ChildProcess = spawn(command, args, {
    cwd,
    // Backend bu süreci izler; uygulama çökse bile kendini kapatır.
    env: { ...process.env, ...env, COPILOT_PARENT_PID: String(process.pid) },
    stdio: ['ignore', 'inherit', 'inherit'],
  })
  child.on('error', (error) => console.error('[backend] başlatılamadı:', error))
  child.on('exit', (code) => {
    if (code !== null && code !== 0) console.error(`[backend] ${code} koduyla kapandı`)
  })
  return { stop: () => void child.kill() }
}
