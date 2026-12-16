import { useEffect, useState } from 'react'
import { openSourceStream } from '../audio/capture'
import { levelFromSamples } from '../audio/level'
import type { Source } from '../ws/protocol'

export type SourceLevel = { level: number; error: string | null }
export type AudioTestLevels = Partial<Record<Source, SourceLevel>>

const FFT_SIZE = 1024

type Meter = { stop: () => void }

async function startMeter(source: Source, micId: string, onLevel: (level: number) => void): Promise<Meter> {
  const stream = await openSourceStream(source, micId)
  const context = new AudioContext()
  const analyser = context.createAnalyser()
  analyser.fftSize = FFT_SIZE
  context.createMediaStreamSource(stream).connect(analyser)
  const samples = new Float32Array(analyser.fftSize)
  let frame = 0
  const tick = (): void => {
    analyser.getFloatTimeDomainData(samples)
    onLevel(levelFromSamples(samples))
    frame = requestAnimationFrame(tick)
  }
  tick()
  return {
    stop: () => {
      cancelAnimationFrame(frame)
      for (const track of stream.getTracks()) track.stop()
      void context.close()
    },
  }
}

function toMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'Ses kaynağı açılamadı'
}

/** Mülakattan önce seçili kaynakların ses seviyesini canlı gösterir. */
export function useAudioTest(isActive: boolean, sources: readonly Source[], micId: string): AudioTestLevels {
  const [levels, setLevels] = useState<AudioTestLevels>({})
  const sourcesKey = sources.join(',')

  useEffect(() => {
    if (!isActive) {
      setLevels({})
      return undefined
    }
    let isDisposed = false
    const meters: Meter[] = []
    const update = (source: Source, next: SourceLevel): void => {
      if (!isDisposed) setLevels((current) => ({ ...current, [source]: next }))
    }
    for (const source of sourcesKey.split(',') as Source[]) {
      startMeter(source, micId, (level) => update(source, { level, error: null }))
        .then((meter) => {
          if (isDisposed) meter.stop()
          else meters.push(meter)
        })
        .catch((cause: unknown) => {
          console.error('Ses testi başlatılamadı:', cause)
          update(source, { level: 0, error: toMessage(cause) })
        })
    }
    return () => {
      isDisposed = true
      for (const meter of meters) meter.stop()
    }
  }, [isActive, sourcesKey, micId])

  return levels
}
