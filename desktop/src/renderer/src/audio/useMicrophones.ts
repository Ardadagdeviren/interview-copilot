import { useEffect, useState } from 'react'
import { type Microphone, toMicrophones } from './microphones'

/** Takılı mikrofonları listeler; aygıt takılıp çıkarıldığında günceller. */
export function useMicrophones(): readonly Microphone[] {
  const [microphones, setMicrophones] = useState<readonly Microphone[]>([])

  useEffect(() => {
    let isDisposed = false
    const reload = async (): Promise<void> => {
      try {
        const devices = await navigator.mediaDevices.enumerateDevices()
        if (!isDisposed) setMicrophones(toMicrophones(devices))
      } catch (error) {
        console.error('Mikrofon listesi alınamadı:', error)
      }
    }
    void reload()
    navigator.mediaDevices.addEventListener('devicechange', reload)
    return () => {
      isDisposed = true
      navigator.mediaDevices.removeEventListener('devicechange', reload)
    }
  }, [])

  return microphones
}
