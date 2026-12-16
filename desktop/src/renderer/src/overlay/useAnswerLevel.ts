import { useCallback, useEffect, useState } from 'react'
import { type AnswerLevel, settingsApi, type UserSettings } from '../api/settings'

export type AnswerLevelControl = {
  level: AnswerLevel | null
  setLevel: (level: AnswerLevel) => void
  error: string | null
}

function toMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'Ayar kaydedilemedi'
}

/**
 * Cevap seviyesini backend ayarlarından okur ve değiştirir. Ayarlar penceresiyle
 * uyumlu kalmak için pencere odağa gelince yeniden yükler.
 */
export function useAnswerLevel(isBackendReady: boolean): AnswerLevelControl {
  const [settings, setSettings] = useState<UserSettings | null>(null)
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(async () => {
    try {
      setSettings(await settingsApi.get())
      setError(null)
    } catch (cause) {
      setError(toMessage(cause))
    }
  }, [])

  useEffect(() => {
    if (!isBackendReady) return undefined
    void reload()
    const onFocus = (): void => void reload()
    window.addEventListener('focus', onFocus)
    return () => window.removeEventListener('focus', onFocus)
  }, [isBackendReady, reload])

  const setLevel = useCallback(
    (level: AnswerLevel) => {
      if (!settings || settings.answer_level === level) return
      const previous = settings
      const next = { ...settings, answer_level: level }
      setSettings(next)
      settingsApi
        .update(next)
        .then(() => setError(null))
        .catch((cause: unknown) => {
          setSettings(previous)
          setError(toMessage(cause))
        })
    },
    [settings],
  )

  return { level: settings?.answer_level ?? null, setLevel, error }
}
