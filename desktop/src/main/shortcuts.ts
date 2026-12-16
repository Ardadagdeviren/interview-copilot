import type { BrowserWindow } from 'electron'
import { GLOBAL_ANSWER_SHORTCUT, IPC } from '../shared/constants'

/** Electron globalShortcut'ın kullandığımız kısmı; testte sahtesi verilir. */
export type ShortcutRegistry = {
  register: (accelerator: string, callback: () => void) => boolean
  unregister: (accelerator: string) => void
}

/**
 * Overlay odakta olmasa da (ör. görüşme uygulaması öndeyken) cevap üretmeyi
 * tetikleyen küresel kısayolu kaydeder. Kayıt başarısızsa false döner.
 */
export function registerAnswerShortcut(
  registry: ShortcutRegistry,
  getOverlay: () => BrowserWindow | null,
): boolean {
  const isRegistered = registry.register(GLOBAL_ANSWER_SHORTCUT, () => {
    const overlay = getOverlay()
    if (overlay && !overlay.isDestroyed()) overlay.webContents.send(IPC.generateAnswerShortcut)
  })
  if (!isRegistered) {
    console.error(`Küresel kısayol kaydedilemedi (${GLOBAL_ANSWER_SHORTCUT}); başka bir uygulama kullanıyor olabilir.`)
  }
  return isRegistered
}

export function unregisterAnswerShortcut(registry: ShortcutRegistry): void {
  registry.unregister(GLOBAL_ANSWER_SHORTCUT)
}
