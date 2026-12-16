import { readFileSync } from 'node:fs'
import { createServer, type Server } from 'node:net'
import { join } from 'node:path'
import { afterEach, describe, expect, it } from 'vitest'
import { BACKEND_PORT, BACKEND_SERVICE_NAME } from '../shared/constants'
import { isOurBackend, isPortFree } from './backendProbe'

describe('isOurBackend', () => {
  it('accepts the health body of this app', () => {
    expect(isOurBackend({ success: true, data: { service: BACKEND_SERVICE_NAME } })).toBe(true)
  })

  it('rejects another program answering on the same port', () => {
    expect(isOurBackend({ detail: 'Not Found' })).toBe(false)
    expect(isOurBackend({ success: true, data: { service: 'something-else' } })).toBe(false)
    expect(isOurBackend(null)).toBe(false)
    expect(isOurBackend('ok')).toBe(false)
  })
})

describe('isPortFree', () => {
  let server: Server | null = null

  afterEach(async () => {
    await new Promise<void>((resolve) => (server ? server.close(() => resolve()) : resolve()))
    server = null
  })

  it('reports a port held by another process as busy', async () => {
    server = createServer()
    await new Promise<void>((resolve) => server?.listen(0, '127.0.0.1', resolve))
    const address = server.address()
    const port = typeof address === 'object' && address ? address.port : 0

    expect(await isPortFree('127.0.0.1', port)).toBe(false)
  })

  it('reports an unused port as free', async () => {
    server = createServer()
    await new Promise<void>((resolve) => server?.listen(0, '127.0.0.1', resolve))
    const address = server.address()
    const port = typeof address === 'object' && address ? address.port : 0
    await new Promise<void>((resolve) => server?.close(() => resolve()))
    server = null

    expect(await isPortFree('127.0.0.1', port)).toBe(true)
  })
})

describe('backend port', () => {
  it('is allowed by the renderer content security policy', () => {
    const html = readFileSync(join(__dirname, '../renderer/index.html'), 'utf8')

    expect(html).toContain(`http://127.0.0.1:${BACKEND_PORT}`)
    expect(html).toContain(`ws://127.0.0.1:${BACKEND_PORT}`)
  })

  it('matches the port the Python server listens on', () => {
    const server = readFileSync(join(__dirname, '../../../backend/app/server.py'), 'utf8')

    expect(server).toContain(`PORT = ${BACKEND_PORT}`)
  })
})
