import type { Source } from '../ws/protocol'
import { buildMicConstraints } from './microphones'
import workletUrl from './pcm-worklet.js?url&no-inline'

const SAMPLE_RATE = 16_000

export type CaptureHandlers = {
  onChunk: (pcm: ArrayBuffer) => void
  onEnded: () => void
}

export type Capture = { stop: () => void }

/** macOS sistem sesi (ekran kaydı) izni verilmemiş. */
export class SystemAudioPermissionError extends Error {
  constructor() {
    super('Sistem sesi için ekran kaydı izni verilmemiş')
    this.name = 'SystemAudioPermissionError'
  }
}

async function getMicStream(micId: string): Promise<MediaStream> {
  return navigator.mediaDevices.getUserMedia(buildMicConstraints(micId))
}

async function getSystemStream(): Promise<MediaStream> {
  await window.copilot.enableLoopbackAudio()
  try {
    // Electron, video istenmeden getDisplayMedia'ya izin vermez.
    const stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true })
    for (const track of stream.getVideoTracks()) {
      track.stop()
      stream.removeTrack(track)
    }
    if (stream.getAudioTracks().length === 0) {
      throw new Error('Sistem sesi alınamadı')
    }
    return stream
  } catch (error) {
    if (error instanceof DOMException && error.name === 'NotAllowedError') {
      throw new SystemAudioPermissionError()
    }
    throw error
  } finally {
    await window.copilot.disableLoopbackAudio()
  }
}

/** Kaynağın ham ses akışını açar (ör. seviye testi için). */
export function openSourceStream(source: Source, micId: string): Promise<MediaStream> {
  return source === 'mic' ? getMicStream(micId) : getSystemStream()
}

/** Kaynağı dinlemeye başlar. İzin verilmezse veya kaynak yoksa hata fırlatır. */
export async function startCapture(
  source: Source,
  micId: string,
  handlers: CaptureHandlers,
): Promise<Capture> {
  const stream = await openSourceStream(source, micId)
  const context = new AudioContext({ sampleRate: SAMPLE_RATE })
  let isStopped = false

  const stop = (): void => {
    if (isStopped) return
    isStopped = true
    for (const track of stream.getTracks()) track.stop()
    void context.close()
  }

  try {
    await context.audioWorklet.addModule(workletUrl)
  } catch (error) {
    stop()
    throw error
  }
  const node = new AudioWorkletNode(context, 'pcm-capture')
  node.port.onmessage = (event: MessageEvent<ArrayBuffer>) => {
    if (!isStopped) handlers.onChunk(event.data)
  }
  context.createMediaStreamSource(stream).connect(node)

  for (const track of stream.getAudioTracks()) {
    track.addEventListener('ended', () => {
      if (isStopped) return
      stop()
      handlers.onEnded()
    })
  }
  return { stop }
}
