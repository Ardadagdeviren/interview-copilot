import { join } from 'node:path'

export const ENV_FILE_NAME = '.env'

export type EnvFileDeps = {
  exists: (path: string) => boolean
  makeDir: (path: string) => void
  copy: (from: string, to: string) => void
}

export type EnvFileResult = { status: 'existing' | 'created'; path: string }

/**
 * Paketlenmiş uygulamada API anahtarları kullanıcının veri klasöründeki .env'de
 * durur. Dosya yoksa örnek şablon oraya kopyalanır; var olan dosyaya dokunulmaz.
 */
export function ensureEnvFile(userDataPath: string, templatePath: string, deps: EnvFileDeps): EnvFileResult {
  const path = join(userDataPath, ENV_FILE_NAME)
  if (deps.exists(path)) return { status: 'existing', path }
  deps.makeDir(userDataPath)
  deps.copy(templatePath, path)
  return { status: 'created', path }
}
