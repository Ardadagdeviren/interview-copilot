import { expect, test } from 'vitest'
import { frameAudio } from './pcm'

test('prefixes audio with the source byte', () => {
  const pcm = new Uint8Array([10, 20]).buffer

  expect([...frameAudio('mic', pcm)]).toEqual([0, 10, 20])
  expect([...frameAudio('system', pcm)]).toEqual([1, 10, 20])
})
