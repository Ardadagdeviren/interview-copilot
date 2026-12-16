import { copyFileSync, existsSync, mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { app, type BrowserWindow, dialog, globalShortcut, ipcMain, session, shell, systemPreferences } from 'electron'
import { initMain as initAudioLoopback } from 'electron-audio-loopback'
import { IPC } from '../shared/constants'
import { type BackendHandle, startBackend } from './backend'
import { isPermissionAllowed } from './permissions'
import { startProxy } from './proxy'
import { registerAnswerShortcut, unregisterAnswerShortcut } from './shortcuts'
import { ensureEnvFile } from './userEnv'
import { createWindowSlot } from './windowSlot'
import { createMainWindow, createOverlayWindow } from './windows'

// Sistem sesi yakalama, uygulama hazır olmadan önce kurulmalı.
initAudioLoopback()

/** Paketlenmiş uygulamanın verileri (ayarlar, .env, veritabanı) geliştirme sürümünden ayrı durur. */
const PACKAGED_DATA_DIR_NAME = 'Interview Copilot'
if (app.isPackaged) app.setPath('userData', join(app.getPath('appData'), PACKAGED_DATA_DIR_NAME))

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

const ENV_TEMPLATE_NAME = 'env.example'

/** Paketlenmiş uygulamada API anahtarlarının yazılacağı .env dosyasını hazırlar; yeni oluşturulduysa yolunu döner. */
function prepareUserEnv(): string | null {
  if (!app.isPackaged) return null
  const result = ensureEnvFile(app.getPath('userData'), join(process.resourcesPath, ENV_TEMPLATE_NAME), {
    exists: existsSync,
    makeDir: (path) => mkdirSync(path, { recursive: true }),
    copy: copyFileSync,
  })
  return result.status === 'created' ? result.path : null
}

/** Açılışı bekletmeden, ana pencerenin üstünde anahtarların nereye yazılacağını söyler. */
async function showEnvHint(window: BrowserWindow, envPath: string): Promise<void> {
  const { response } = await dialog.showMessageBox(window, {
    type: 'info',
    buttons: ['Dosyayı göster', 'Tamam'],
    defaultId: 0,
    message: 'API anahtarlarını gir',
    detail: `Deepgram anahtarını ve proxy anahtarını şu dosyaya yaz, sonra uygulamayı yeniden aç:\n${envPath}`,
  })
  if (response === 0) shell.showItemInFolder(envPath)
}

async function bootstrap(): Promise<void> {
  let newEnvPath: string | null = null
  try {
    newEnvPath = prepareUserEnv()
  } catch (error) {
    dialog.showErrorBox('Ayar dosyası hazırlanamadı', error instanceof Error ? error.message : String(error))
  }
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
  const mainWindow = main.open()
  registerAnswerShortcut(globalShortcut, overlay.get)
  if (newEnvPath) void showEnvHint(mainWindow, newEnvPath)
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
