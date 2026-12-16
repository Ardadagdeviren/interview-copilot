import { app, BrowserWindow, dialog, globalShortcut, ipcMain, session, shell, systemPreferences } from 'electron'
import { initMain as initAudioLoopback } from 'electron-audio-loopback'
import { IPC } from '../shared/constants'
import { type BackendHandle, startBackend } from './backend'
import { isPermissionAllowed } from './permissions'
import { startProxy } from './proxy'
import { registerAnswerShortcut, unregisterAnswerShortcut } from './shortcuts'
import { createOverlayWindow, createPanelWindow, type PanelKind } from './windows'

// Sistem sesi yakalama, uygulama hazır olmadan önce kurulmalı.
initAudioLoopback()

const SCREEN_SETTINGS_URL =
  'x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture'

let overlayWindow: BrowserWindow | null = null
const panelWindows = new Map<PanelKind, BrowserWindow>()
let backend: BackendHandle | null = null

function openPanel(kind: PanelKind): void {
  const existing = panelWindows.get(kind)
  if (existing && !existing.isDestroyed()) {
    existing.focus()
    return
  }
  const window = createPanelWindow(kind)
  panelWindows.set(kind, window)
  window.on('closed', () => panelWindows.delete(kind))
}

function allowMediaPermissions(): void {
  session.defaultSession.setPermissionRequestHandler((_webContents, permission, callback) => {
    callback(isPermissionAllowed(permission))
  })
}

async function bootstrap(): Promise<void> {
  // Proxy beklenmez: açılışı geciktirmesin, backend ilk Claude çağrısında zaten hazır olur.
  void startProxy()
  try {
    backend = await startBackend()
  } catch (error) {
    dialog.showErrorBox('Backend başlatılamadı', error instanceof Error ? error.message : String(error))
  }
  if (process.platform === 'darwin') {
    await systemPreferences.askForMediaAccess('microphone')
  }
  allowMediaPermissions()
  ipcMain.handle(IPC.openProfiles, () => openPanel('profiles'))
  ipcMain.handle(IPC.openSettings, () => openPanel('settings'))
  ipcMain.handle(IPC.openPractice, () => openPanel('practice'))
  ipcMain.handle(IPC.openScreenSettings, () => shell.openExternal(SCREEN_SETTINGS_URL))
  ipcMain.handle(IPC.quit, () => app.quit())
  overlayWindow = createOverlayWindow()
  overlayWindow.on('closed', () => app.quit())
  registerAnswerShortcut(globalShortcut, () => overlayWindow)
}

// İkinci kez açılırsa yeni kopya kapanır, açık olan pencere öne gelir.
if (app.requestSingleInstanceLock()) {
  app.on('second-instance', () => overlayWindow?.show())
  void app.whenReady().then(bootstrap)
} else {
  console.error('Interview Copilot zaten açık; bu kopya kapanıyor.')
  app.quit()
}

app.on('window-all-closed', () => app.quit())
app.on('will-quit', () => unregisterAnswerShortcut(globalShortcut))

// Uygulama nasıl kapanırsa kapansın backend arkada çalışır kalmamalı.
process.on('exit', () => backend?.stop())
for (const signal of ['SIGINT', 'SIGTERM'] as const) {
  process.on(signal, () => app.quit())
}
