import { useCallback, useState } from 'react'

export const MIN_FONT_SIZE = 12
export const MAX_FONT_SIZE = 24
export const DEFAULT_FONT_SIZE = 15
const FONT_SIZE_STORAGE_KEY = 'copilot.answerFontSize'

/** Yazı boyutunu adım kadar değiştirir; sınırların dışına çıkmaz. */
export function stepFontSize(current: number, delta: number): number {
  return Math.min(MAX_FONT_SIZE, Math.max(MIN_FONT_SIZE, current + delta))
}

/** Saklanan değeri okur; geçersizse varsayılana döner. */
export function parseFontSize(stored: string | null): number {
  const value = Number(stored)
  if (stored === null || !Number.isInteger(value)) return DEFAULT_FONT_SIZE
  return stepFontSize(value, 0)
}

/** Cevap yazı boyutu; localStorage'da saklanır. */
export function useAnswerFontSize(): [number, (delta: number) => void] {
  const [size, setSize] = useState(() => parseFontSize(localStorage.getItem(FONT_SIZE_STORAGE_KEY)))
  const step = useCallback((delta: number) => {
    setSize((current) => {
      const next = stepFontSize(current, delta)
      localStorage.setItem(FONT_SIZE_STORAGE_KEY, String(next))
      return next
    })
  }, [])
  return [size, step]
}
