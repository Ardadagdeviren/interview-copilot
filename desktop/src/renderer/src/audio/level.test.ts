import { describe, expect, it } from 'vitest'
import { levelFromSamples } from './level'

const constant = (value: number, length = 256): Float32Array => new Float32Array(length).fill(value)

describe('levelFromSamples', () => {
  it('returns 0 for silence and empty input', () => {
    expect(levelFromSamples(new Float32Array())).toBe(0)
    expect(levelFromSamples(constant(0))).toBe(0)
    expect(levelFromSamples(constant(0.001))).toBe(0)
  })

  it('caps loud input at 1', () => {
    expect(levelFromSamples(constant(0.9))).toBe(1)
  })

  it('grows with loudness', () => {
    const quiet = levelFromSamples(constant(0.01))
    const normal = levelFromSamples(constant(0.05))
    expect(quiet).toBeGreaterThan(0)
    expect(normal).toBeGreaterThan(quiet)
    expect(normal).toBeLessThan(1)
  })
})
