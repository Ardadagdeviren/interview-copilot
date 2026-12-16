/** Sessizliğin altında kalan RMS; bunun altı 0 sayılır. */
const SILENCE_RMS = 0.002
/** Konuşma için tipik üst RMS; bu ve üstü dolu çubuk. */
const LOUD_RMS = 0.25

/**
 * Ses örneklerinden 0-1 arası seviye üretir. Logaritmik ölçek kullanır;
 * böylece kısık konuşma da göstergede görünür.
 */
export function levelFromSamples(samples: Float32Array): number {
  if (samples.length === 0) return 0
  let sumOfSquares = 0
  for (const sample of samples) sumOfSquares += sample * sample
  const rms = Math.sqrt(sumOfSquares / samples.length)
  if (rms <= SILENCE_RMS) return 0
  const level = Math.log(rms / SILENCE_RMS) / Math.log(LOUD_RMS / SILENCE_RMS)
  return Math.min(1, level)
}
