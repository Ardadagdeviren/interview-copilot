import type { PageId } from './pages'

/** Sayfada kaydedilmemiş değişiklik varsa true döner. */
export type DirtyCheck = () => boolean

export type PageGuard = {
  /** Sayfanın kontrolünü kaydeder; kaydı kaldıran fonksiyon döner. */
  register: (page: PageId, check: DirtyCheck) => () => void
  hasUnsavedChanges: (page: PageId) => boolean
}

/** Ana penceredeki sayfaların kaydedilmemiş değişiklik kontrollerini tutar. */
export function createPageGuard(): PageGuard {
  let checks: ReadonlyMap<PageId, DirtyCheck> = new Map()

  const register = (page: PageId, check: DirtyCheck): (() => void) => {
    checks = new Map(checks).set(page, check)
    return () => {
      // Aynı sayfaya sonradan kaydolan kontrol silinmesin.
      if (checks.get(page) !== check) return
      const next = new Map(checks)
      next.delete(page)
      checks = next
    }
  }

  const hasUnsavedChanges = (page: PageId): boolean => checks.get(page)?.() ?? false

  return { register, hasUnsavedChanges }
}

/** Sayfa temizse ya da kullanıcı onaylarsa sayfadan çıkılabilir. */
export function canLeavePage(guard: PageGuard, page: PageId, confirm: () => boolean): boolean {
  return !guard.hasUnsavedChanges(page) || confirm()
}
