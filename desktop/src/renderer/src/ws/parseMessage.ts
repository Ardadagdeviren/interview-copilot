/**
 * Sunucudan gelen WebSocket metnini güvenle çözer.
 *
 * Yalnızca beklenen tiplerden biri olan nesneler kabul edilir; böylece
 * backend'in yeni ya da bozuk bir mesajı arayüzü çökertmez.
 */
export function parseTypedMessage<T extends { type: string }>(
  raw: unknown,
  knownTypes: ReadonlySet<string>,
): T | null {
  if (typeof raw !== 'string') return null
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch {
    console.error('Sunucu mesajı çözümlenemedi')
    return null
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return null
  const type: unknown = (parsed as { type?: unknown }).type
  if (typeof type !== 'string') return null
  if (!knownTypes.has(type)) {
    console.warn(`Bilinmeyen sunucu mesajı yok sayıldı: ${type}`)
    return null
  }
  return parsed as T
}
