import { BACKEND_HTTP_URL } from '../../../shared/constants'

type Envelope<T> = { success: boolean; data: T | null; error: unknown }

const GENERIC_ERROR = 'İstek başarısız oldu'
const VALIDATION_ERROR = 'Girilen bilgiler geçersiz'

function errorMessage(body: Envelope<unknown> | { detail?: unknown } | null): string {
  if (body && 'error' in body && typeof body.error === 'string') return body.error
  if (body && 'detail' in body) return VALIDATION_ERROR
  return GENERIC_ERROR
}

/** Backend'e istek atar; başarısızsa kullanıcıya gösterilebilir mesajla hata fırlatır. */
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${BACKEND_HTTP_URL}${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json' },
    })
  } catch {
    throw new Error("Backend'e ulaşılamıyor")
  }
  const body = (await response.json().catch(() => null)) as Envelope<T> | null
  if (!response.ok || !body?.success) throw new Error(errorMessage(body))
  return body.data as T
}
