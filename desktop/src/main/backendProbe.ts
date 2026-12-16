import { createServer } from 'node:net'
import { BACKEND_SERVICE_NAME } from '../shared/constants'

/** Sağlık yanıtı bu uygulamanın backend'inden mi geliyor? Aynı porttaki başka bir program da 200 dönebilir. */
export function isOurBackend(body: unknown): boolean {
  if (typeof body !== 'object' || body === null || !('data' in body)) return false
  const { data } = body
  if (typeof data !== 'object' || data === null || !('service' in data)) return false
  return data.service === BACKEND_SERVICE_NAME
}

/** Port boşsa true; başka bir süreç dinliyorsa false. */
export function isPortFree(host: string, port: number): Promise<boolean> {
  return new Promise((resolve) => {
    const probe = createServer()
    probe.once('error', () => resolve(false))
    probe.once('listening', () => probe.close(() => resolve(true)))
    probe.listen(port, host)
  })
}
