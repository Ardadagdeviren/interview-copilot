import { describe, expect, test } from 'vitest'
import { buildMicConstraints, resolveMicId, toMicrophones } from './microphones'

const device = (kind: MediaDeviceKind, deviceId: string, label: string): MediaDeviceInfo =>
  ({ kind, deviceId, label, groupId: '' }) as MediaDeviceInfo

describe('toMicrophones', () => {
  test('keeps real audio inputs and drops pseudo and non-input devices', () => {
    const microphones = toMicrophones([
      device('audioinput', 'default', 'Default - AirPods'),
      device('audioinput', 'abc', 'AirPods'),
      device('audioinput', 'def', 'MacBook Air Microphone'),
      device('audiooutput', 'out', 'Speakers'),
    ])

    expect(microphones).toEqual([
      { id: 'abc', label: 'AirPods' },
      { id: 'def', label: 'MacBook Air Microphone' },
    ])
  })

  test('falls back to a numbered label when the label is hidden', () => {
    expect(toMicrophones([device('audioinput', 'abc', '')])).toEqual([{ id: 'abc', label: 'Mikrofon 1' }])
  })
})

describe('resolveMicId', () => {
  const microphones = [{ id: 'abc', label: 'AirPods' }]

  test('keeps the stored microphone while it is connected', () => {
    expect(resolveMicId('abc', microphones)).toBe('abc')
  })

  test('returns the default when the stored microphone is unplugged or unset', () => {
    expect(resolveMicId('gone', microphones)).toBe('')
    expect(resolveMicId(null, microphones)).toBe('')
  })
})

describe('buildMicConstraints', () => {
  test('requests the exact device when one is chosen', () => {
    expect(buildMicConstraints('abc')).toEqual({ audio: { deviceId: { exact: 'abc' } } })
  })

  test('requests the system default otherwise', () => {
    expect(buildMicConstraints('')).toEqual({ audio: true })
  })
})
