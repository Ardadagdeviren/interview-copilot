import { useEffect } from 'react'

const TEXT_ENTRY_TAGS = new Set(['INPUT', 'TEXTAREA', 'SELECT'])

export type ShortcutKey = {
  code: string
  repeat: boolean
  metaKey: boolean
  ctrlKey: boolean
  altKey: boolean
  shiftKey: boolean
  targetTag: string
}

/** Yalnızca düz Space; form alanında yazarken veya seçim yaparken tetiklenmez. */
export function isGenerateAnswerKey(key: ShortcutKey): boolean {
  if (key.code !== 'Space' || key.repeat) return false
  if (key.metaKey || key.ctrlKey || key.altKey || key.shiftKey) return false
  return !TEXT_ENTRY_TAGS.has(key.targetTag.toUpperCase())
}

/** Küresel kısayolun platforma göre gösterilecek adı. */
export function globalShortcutLabel(platform: string): string {
  return platform.toUpperCase().startsWith('MAC') ? '⌘⇧Space' : 'Ctrl+Shift+Space'
}

export const GLOBAL_ANSWER_SHORTCUT_LABEL = globalShortcutLabel(typeof navigator === 'undefined' ? '' : navigator.platform)

/**
 * Pencere odaktayken Space ile, başka bir uygulama öndeyken de küresel
 * kısayolla cevap üretir.
 */
export function useGenerateAnswerKey(isEnabled: boolean, onGenerate: () => void): void {
  useEffect(() => {
    if (!isEnabled) return undefined
    return window.copilot.onGenerateAnswerShortcut(onGenerate)
  }, [isEnabled, onGenerate])

  useEffect(() => {
    if (!isEnabled) return undefined
    const handleKeyDown = (event: KeyboardEvent): void => {
      const targetTag = event.target instanceof Element ? event.target.tagName : ''
      const { code, repeat, metaKey, ctrlKey, altKey, shiftKey } = event
      if (!isGenerateAnswerKey({ code, repeat, metaKey, ctrlKey, altKey, shiftKey, targetTag })) return
      // Odaktaki bir düğmenin (ör. Durdur) Space ile tıklanmasını engeller.
      event.preventDefault()
      onGenerate()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isEnabled, onGenerate])
}
