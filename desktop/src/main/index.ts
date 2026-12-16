import { app, dialog, globalShortcut, ipcMain, session, shell, systemPreferences } from 'electron'
import { initMain as initAudioLoopback } from 'electron-audio-loopback'
import { IPC } from '../shared/constants'
import { type BackendHandle, startBackend } from './backend'
import { isPermissionAllowed } from './permissions'
import { startProxy } from './proxy'
import { registerAnswerShortcut, unregisterAnswerShortcut } from './shortcuts'
import { createWindowSlot } from './windowSlot'
import { createMainWindow, createOverlayWindow } from './windows'

// Sistem sesi yakalama, uygulama hazır olmadan önce kurulmalı.
initAudioLoopback()

const SCREEN_SETTINGS_URL =
  'x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture'

const overlay = createWindowSlot(createOverlayWindow)
const main = createWindowSlot(() => {
  const window = createMainWindow()
  // Ana pencere kapanınca uygulama kapanır; Copilot penceresi tek başına kalmaz.
  window.on('closed', () => app.quit())
  return window
})
let backend: BackendHandle | null = null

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
  ipcMain.handle(IPC.openCopilot, () => void overlay.open())
  ipcMain.handle(IPC.showMain, () => void main.open())
  ipcMain.handle(IPC.openScreenSettings, () => shell.openExternal(SCREEN_SETTINGS_URL))
  main.open()
  registerAnswerShortcut(globalShortcut, overlay.get)
}

// İkinci kez açılırsa yeni kopya kapanır, açık olan pencere öne gelir.
if (app.requestSingleInstanceLock()) {
  app.on('second-instance', () => void main.open())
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
