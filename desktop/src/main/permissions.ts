/**
 * Uygulamanın kendi pencerelerine verilen tarayıcı izinleri.
 * `media`: mikrofon. `display-capture`: getDisplayMedia ile sistem sesi
 * (Electron bunu ekran yakalama izni olarak sorar; reddedilirse NotAllowedError gelir).
 */
const ALLOWED_PERMISSIONS: ReadonlySet<string> = new Set(['media', 'display-capture'])

export function isPermissionAllowed(permission: string): boolean {
  return ALLOWED_PERMISSIONS.has(permission)
}
