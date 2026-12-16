import { join } from 'node:path'
import { BrowserWindow, dialog, shell } from 'electron'

const OVERLAY_SIZE = { width: 460, height: 680, minWidth: 360, minHeight: 420 }
const MAIN_SIZE = { width: 1080, height: 760, minWidth: 820, minHeight: 560 }
const MAIN_TITLE = 'Interview Copilot'
const MAIN_BACKGROUND = '#14161a'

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
  confirmBeforeClose(window, LIVE_INTERVIEW)
  loadRoute(window, 'overlay')
  return window
}

type CloseConfirmation = { message: string; detail: string; confirmLabel: string }

const UNSAVED_CHANGES: CloseConfirmation = {
  message: 'Kaydedilmemiş değişiklikler var.',
  detail: 'Pencere kapatılırsa bu değişiklikler kaybolur.',
  confirmLabel: 'Kaydetmeden kapat',
}

const LIVE_INTERVIEW: CloseConfirmation = {
  message: 'Mülakat devam ediyor.',
  detail: 'Copilot penceresi kapatılırsa mülakat biter.',
  confirmLabel: 'Mülakatı bitir ve kapat',
}

/** Sayfa kapanmayı engellerse (beforeunload) kapatmadan önce kullanıcıya sorar. */
function confirmBeforeClose(window: BrowserWindow, confirmation: CloseConfirmation): void {
  window.webContents.on('will-prevent-unload', (event) => {
    const choice = dialog.showMessageBoxSync(window, {
      type: 'question',
      buttons: [confirmation.confirmLabel, 'Vazgeç'],
      defaultId: 1,
      cancelId: 1,
      message: confirmation.message,
      detail: confirmation.detail,
    })
    // preventDefault, sayfanın kapanmayı engellemesini yok sayar.
    if (choice === 0) event.preventDefault()
  })
}

/** Profiller, deneme mülakatı ve ayarların sayfa olarak bulunduğu ana pencere. */
export function createMainWindow(): BrowserWindow {
  const window = new BrowserWindow({
    ...MAIN_SIZE,
    title: MAIN_TITLE,
    backgroundColor: MAIN_BACKGROUND,
    show: false,
    webPreferences,
  })
  window.once('ready-to-show', () => window.show())
  blockNavigation(window)
  confirmBeforeClose(window, UNSAVED_CHANGES)
  loadRoute(window, 'main')
  return window
}
