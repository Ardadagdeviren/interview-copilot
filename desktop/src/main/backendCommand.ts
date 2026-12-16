import { join } from 'node:path'

/** Backend'in .env ve veritabanını nerede tutacağını söyleyen ortam değişkeni (backend/app/config.py). */
export const DATA_DIR_ENV = 'COPILOT_DATA_DIR'
export const PACKAGED_BACKEND_NAME = 'copilot-backend'

export type BackendLocation =
  | { isPackaged: false; appPath: string }
  | { isPackaged: true; resourcesPath: string; userDataPath: string }

export type BackendCommand = {
  command: string
  args: readonly string[]
  cwd: string
  /** Sürece eklenecek ortam değişkenleri. */
  env: Readonly<Record<string, string>>
  /** Bulunamazsa kullanıcıya gösterilecek açıklama. */
  missingHint: string
}

/**
 * Geliştirmede backend, projedeki sanal ortamın Python'uyla çalışır.
 * Paketlenmiş uygulamada uygulamanın içindeki derlenmiş backend çalışır ve
 * verilerini kullanıcının uygulama veri klasöründe tutar.
 */
export function backendCommand(location: BackendLocation): BackendCommand {
  if (!location.isPackaged) {
    const cwd = join(location.appPath, '..', 'backend')
    return {
      command: join(cwd, '.venv', 'bin', 'python'),
      args: ['-m', 'app.server'],
      cwd,
      env: {},
      missingHint: '"backend" klasöründe "uv sync" çalıştır.',
    }
  }
  const cwd = join(location.resourcesPath, 'backend', PACKAGED_BACKEND_NAME)
  return {
    command: join(cwd, PACKAGED_BACKEND_NAME),
    args: [],
    cwd,
    env: { [DATA_DIR_ENV]: location.userDataPath },
    missingHint: 'Uygulama paketi eksik; yeniden paketlenmesi gerekiyor.',
  }
}
