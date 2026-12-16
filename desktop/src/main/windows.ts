import { join } from 'node:path'
import { BrowserWindow, dialog, shell } from 'electron'

const OVERLAY_SIZE = { width: 460, height: 680, minWidth: 360, minHeight: 420 }
const PROFILES_SIZE = { width: 980, height: 720, minWidth: 760, minHeight: 520 }
const SETTINGS_SIZE = { width: 520, height: 560, minWidth: 420, minHeight: 420 }
const PRACTICE_SIZE = { width: 1000, height: 760, minWidth: 780, minHeight: 560 }

export type PanelKind = 'profiles' | 'settings' | 'practice'

const PANELS: Record<PanelKind, { title: string; size: typeof PROFILES_SIZE }> = {
  profiles: { title: 'Profiller', size: PROFILES_SIZE },
  settings: { title: 'Ayarlar', size: SETTINGS_SIZE },
  practice: { title: 'Deneme Mülakatı', size: PRACTICE_SIZE },
}

const webPreferences = {
  preload: join(__dirname, '../preload/index.js'),
  contextIsolation: true,
  nodeIntegration: false,
  sandbox: true,
}

function loadRoute(window: BrowserWindow, route: string): void {
  const devUrl = process.env['ELECTRON_RENDERER_URL']
  if (devUrl) {
    void window.loadURL(`${devUrl}#${route}`)
  } else {
    void window.loadFile(join(__dirname, '../renderer/index.html'), { hash: route })
  }
}

function blockNavigation(window: BrowserWindow): void {
  window.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith('https://')) void shell.openExternal(url)
    return { action: 'deny' }
  })
  window.webContents.on('will-navigate', (event) => event.preventDefault())
}

export function createOverlayWindow(): BrowserWindow {
  const window = new BrowserWindow({
    ...OVERLAY_SIZE,
    frame: false,
    transparent: true,
    hasShadow: false,
    alwaysOnTop: true,
    fullscreenable: false,
    webPreferences,
  })
  window.setAlwaysOnTop(true, 'screen-saver')
  window.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true })
  blockNavigation(window)
  loadRoute(window, 'overlay')
  return window
}

/** Sayfa kaydedilmemiş değişiklik bildirirse kapatmadan önce kullanıcıya sorar. */
function confirmUnsavedClose(window: BrowserWindow): void {
  window.webContents.on('will-prevent-unload', (event) => {
    const choice = dialog.showMessageBoxSync(window, {
      type: 'question',
      buttons: ['Kaydetmeden kapat', 'Vazgeç'],
      defaultId: 1,
      cancelId: 1,
      message: 'Kaydedilmemiş değişiklikler var.',
      detail: 'Pencere kapatılırsa bu değişiklikler kaybolur.',
    })
    // preventDefault, sayfanın kapanmayı engellemesini yok sayar.
    if (choice === 0) event.preventDefault()
  })
}

export function createPanelWindow(kind: PanelKind): BrowserWindow {
  const window = new BrowserWindow({
    ...PANELS[kind].size,
    title: PANELS[kind].title,
    backgroundColor: '#14161a',
    webPreferences,
  })
  blockNavigation(window)
  confirmUnsavedClose(window)
  loadRoute(window, kind)
  return window
}
