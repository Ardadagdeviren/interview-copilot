import { useCallback, useState } from 'react'

/** localStorage'da saklanan açık/kapalı tercih. */
export function useStoredToggle(storageKey: string): [boolean, (next: boolean) => void] {
  const [isOn, setIsOn] = useState<boolean>(() => localStorage.getItem(storageKey) === 'true')
  const update = useCallback(
    (next: boolean) => {
      setIsOn(next)
      localStorage.setItem(storageKey, String(next))
    },
    [storageKey],
  )
  return [isOn, update]
}
