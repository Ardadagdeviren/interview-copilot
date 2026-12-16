// Ses iş parçacığında çalışır: Float32 örnekleri 16 bit PCM'e çevirip
// yaklaşık 100 ms'lik parçalar halinde ana iş parçacığına yollar.
const CHUNK_SAMPLES = 1600
const INT16_MAX = 0x7fff

class PcmCaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super()
    this.buffer = new Int16Array(CHUNK_SAMPLES)
    this.length = 0
  }

  process(inputs) {
    const channel = inputs[0]?.[0]
    if (!channel) return true
    for (let i = 0; i < channel.length; i += 1) {
      const sample = Math.max(-1, Math.min(1, channel[i]))
      this.buffer[this.length] = Math.round(sample * INT16_MAX)
      this.length += 1
      if (this.length === CHUNK_SAMPLES) {
        const chunk = this.buffer.buffer
        this.port.postMessage(chunk, [chunk])
        this.buffer = new Int16Array(CHUNK_SAMPLES)
        this.length = 0
      }
    }
    return true
  }
}

registerProcessor('pcm-capture', PcmCaptureProcessor)
