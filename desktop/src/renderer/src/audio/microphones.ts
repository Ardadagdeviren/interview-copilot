export type Microphone = { id: string; label: string }

/** Boş kimlik, sistemin varsayılan mikrofonu demektir. */
export const DEFAULT_MIC_ID = ''

// Chromium'un gerçek aygıtlara ek olarak listelediği takma girişler.
const PSEUDO_DEVICE_IDS = new Set(['default', 'communications'])

export function toMicrophones(devices: readonly MediaDeviceInfo[]): Microphone[] {
  return devices
    .filter((device) => device.kind === 'audioinput' && !PSEUDO_DEVICE_IDS.has(device.deviceId))
    .map((device, index) => ({
      id: device.deviceId,
      label: device.label || `Mikrofon ${index + 1}`,
    }))
}

/** Kayıtlı mikrofon artık takılı değilse varsayılana döner. */
export function resolveMicId(storedId: string | null, microphones: readonly Microphone[]): string {
  if (storedId && microphones.some((microphone) => microphone.id === storedId)) return storedId
  return DEFAULT_MIC_ID
}

export function buildMicConstraints(micId: string): MediaStreamConstraints {
  return { audio: micId === DEFAULT_MIC_ID ? true : { deviceId: { exact: micId } } }
}
