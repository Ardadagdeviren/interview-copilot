import { createContext, type RefObject, useContext, useEffect } from 'react'
import type { PageGuard } from './pageGuard'
import type { PageId } from './pages'

export const PageGuardContext = createContext<PageGuard | null>(null)

/**
 * Sayfadaki kaydedilmemiş değişikliği iki yerde korur: menüden başka sayfaya
 * geçerken (ana pencere sorar) ve pencere kapanırken (ana süreç sorar).
 */
export function useUnsavedChangesGuard(page: PageId, isDirtyRef: RefObject<boolean>): void {
  const guard = useContext(PageGuardContext)

  useEffect(() => guard?.register(page, () => isDirtyRef.current), [guard, page, isDirtyRef])

  useEffect(() => {
    const handleBeforeUnload = (event: BeforeUnloadEvent): void => {
      if (!isDirtyRef.current) return
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', handleBeforeUnload)
    return () => window.removeEventListener('beforeunload', handleBeforeUnload)
  }, [isDirtyRef])
}
