import { SOURCE_PREFIX, type Source } from '../ws/protocol'

/** PCM verisinin başına kaynak baytını ekleyip WebSocket çerçevesi üretir. */
export function frameAudio(source: Source, pcm: ArrayBuffer): Uint8Array<ArrayBuffer> {
  const frame = new Uint8Array(pcm.byteLength + 1)
  frame[0] = SOURCE_PREFIX[source]
  frame.set(new Uint8Array(pcm), 1)
  return frame
}
