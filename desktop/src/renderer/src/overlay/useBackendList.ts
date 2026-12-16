import { useCallback, useEffect, useState } from 'react'
import { type Interviewer, interviewersApi } from '../api/interviewers'
import { type Profile, profilesApi } from '../api/profiles'

type BackendList<T> = { items: readonly T[]; error: string | null }

/** Listeyi yükler; pencere odağa geldiğinde ve bağlantı açıldığında yeniler. */
function useBackendList<T>(isBackendReady: boolean, load: () => Promise<T[]>, failure: string): BackendList<T> {
  const [items, setItems] = useState<readonly T[]>([])
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(async () => {
    try {
      setItems(await load())
      setError(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : failure)
    }
  }, [load, failure])

  useEffect(() => {
    if (!isBackendReady) return
    void reload()
    const onFocus = (): void => void reload()
    window.addEventListener('focus', onFocus)
    return () => window.removeEventListener('focus', onFocus)
  }, [isBackendReady, reload])

  return { items, error }
}

export function useProfiles(isBackendReady: boolean): BackendList<Profile> {
  return useBackendList(isBackendReady, profilesApi.list, 'Profiller yüklenemedi')
}

export function useInterviewers(isBackendReady: boolean): BackendList<Interviewer> {
  return useBackendList(isBackendReady, interviewersApi.list, 'Mülakatçılar yüklenemedi')
}
