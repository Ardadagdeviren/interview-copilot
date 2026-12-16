/** Electron BrowserWindow'un burada kullanılan kısmı; testte sahtesi verilir. */
export type ManagedWindow = {
  isDestroyed: () => boolean
  isMinimized: () => boolean
  restore: () => void
  show: () => void
  focus: () => void
  once: (event: 'closed', listener: () => void) => unknown
}

export type WindowSlot<T extends ManagedWindow> = {
  /** Açık pencereyi, yoksa null döner. */
  get: () => T | null
  /** Pencere açıksa öne getirir, değilse yenisini oluşturur. */
  open: () => T
}

/** Aynı türden en fazla bir pencere tutar; kapanan pencerenin referansı bırakılır. */
export function createWindowSlot<T extends ManagedWindow>(create: () => T): WindowSlot<T> {
  let current: T | null = null

  const get = (): T | null => (current && !current.isDestroyed() ? current : null)

  const open = (): T => {
    const existing = get()
    if (existing) {
      if (existing.isMinimized()) existing.restore()
      existing.show()
      existing.focus()
      return existing
    }
    const created = create()
    current = created
    created.once('closed', () => {
      if (current === created) current = null
    })
    return created
  }

  return { get, open }
}
