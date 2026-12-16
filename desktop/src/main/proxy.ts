import { execFile } from 'node:child_process'
import { existsSync } from 'node:fs'
import { setTimeout as delay } from 'node:timers/promises'

/** EasyCLIProxyAPI, ayarlarında "start-core-on-launch" açıkken proxy'yi kendisi başlatır. */
export const PROXY_APP_PATH = '/Applications/EasyCLIProxyAPI.app'
export const PROXY_URL = 'http://127.0.0.1:8317/'

const PROBE_TIMEOUT_MS = 1_000
const START_TIMEOUT_MS = 20_000
const POLL_MS = 500

export type ProxyResult = 'already-running' | 'started' | 'not-installed' | 'launch-failed' | 'timeout'

export type ProxyDeps = {
  isUp: () => Promise<boolean>
  isInstalled: () => boolean
  launch: () => Promise<void>
  sleep: (ms: number) => Promise<void>
  timeoutMs: number
  pollMs: number
}

/** Proxy çalışmıyorsa EasyCLIProxyAPI'yi açar ve proxy cevap verene kadar bekler. Hata fırlatmaz. */
export async function ensureProxy(deps: ProxyDeps): Promise<ProxyResult> {
  if (await deps.isUp()) return 'already-running'
  if (!deps.isInstalled()) return 'not-installed'
  try {
    await deps.launch()
  } catch {
    return 'launch-failed'
  }
  for (let waited = 0; waited < deps.timeoutMs; waited += deps.pollMs) {
    await deps.sleep(deps.pollMs)
    if (await deps.isUp()) return 'started'
  }
  return 'timeout'
}

async function isProxyUp(): Promise<boolean> {
  try {
    await fetch(PROXY_URL, { signal: AbortSignal.timeout(PROBE_TIMEOUT_MS) })
    return true
  } catch {
    return false
  }
}

/** -g: uygulama arka planda açılır, overlay'den odağı çalmaz. */
function openProxyApp(): Promise<void> {
  return new Promise((resolve, reject) => {
    execFile('open', ['-g', '-a', PROXY_APP_PATH], (error) => (error ? reject(error) : resolve()))
  })
}

const RESULT_MESSAGES: Record<ProxyResult, string | null> = {
  'already-running': null,
  started: 'EasyCLIProxyAPI açıldı, proxy hazır.',
  'not-installed': `EasyCLIProxyAPI bulunamadı (${PROXY_APP_PATH}); proxy otomatik açılmadı.`,
  'launch-failed': 'EasyCLIProxyAPI açılamadı.',
  timeout: `EasyCLIProxyAPI açıldı ama proxy ${START_TIMEOUT_MS / 1000} sn içinde cevap vermedi.`,
}

/** Uygulama açılırken Claude proxy'sini de ayağa kaldırır (yalnızca macOS). */
export async function startProxy(): Promise<ProxyResult | null> {
  if (process.platform !== 'darwin') return null
  const result = await ensureProxy({
    isUp: isProxyUp,
    isInstalled: () => existsSync(PROXY_APP_PATH),
    launch: openProxyApp,
    sleep: (ms) => delay(ms),
    timeoutMs: START_TIMEOUT_MS,
    pollMs: POLL_MS,
  })
  const message = RESULT_MESSAGES[result]
  if (message) console.warn(`[proxy] ${message}`)
  return result
}
