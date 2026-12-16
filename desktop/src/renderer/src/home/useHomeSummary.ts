import { useCallback, useEffect, useState } from 'react'
import { interviewersApi } from '../api/interviewers'
import { profilesApi } from '../api/profiles'
import { settingsApi, type UserSettings } from '../api/settings'

/** Backend açılırken ilk istekler düşebilir; bu aralıkla yeniden denenir. */
const RETRY_DELAY_MS = 2_000

export type ProfileSummary = { id: number; name: string }

export type HomeSummary = {
  profiles: readonly ProfileSummary[]
  interviewerCount: number
  settings: UserSettings
}

export type HomeSummaryState =
  | { status: 'loading' }
  | { status: 'ready'; summary: HomeSummary }
  | { status: 'error'; message: string }

async function loadSummary(): Promise<HomeSummary> {
  const [profiles, interviewers, settings] = await Promise.all([
    profilesApi.list(),
    interviewersApi.list(),
    settingsApi.get(),
  ])
  return {
    profiles: profiles.map((profile) => ({ id: profile.id, name: profile.name })),
    interviewerCount: interviewers.length,
    settings,
  }
}

/** Ana sayfadaki özet; backend hazır olana kadar yeniden dener, pencere odaklanınca yenilenir. */
export function useHomeSummary(): HomeSummaryState {
  const [state, setState] = useState<HomeSummaryState>({ status: 'loading' })

  const load = useCallback(async (): Promise<boolean> => {
    try {
      setState({ status: 'ready', summary: await loadSummary() })
      return true
    } catch (cause) {
      setState({ status: 'error', message: cause instanceof Error ? cause.message : 'Özet yüklenemedi' })
      return false
    }
  }, [])

  useEffect(() => {
    let isActive = true
    let timer: ReturnType<typeof setTimeout> | undefined

    const attempt = async (): Promise<void> => {
      const isLoaded = await load()
      if (!isLoaded && isActive) timer = setTimeout(() => void attempt(), RETRY_DELAY_MS)
    }
    void attempt()

    const onFocus = (): void => void load()
    window.addEventListener('focus', onFocus)
    return () => {
      isActive = false
      clearTimeout(timer)
      window.removeEventListener('focus', onFocus)
    }
  }, [load])

  return state
}
