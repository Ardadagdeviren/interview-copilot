/** Kullanıcı en alttan bu kadar pikselden yakınsa otomatik kaydırma sürer. */
const STICKY_THRESHOLD_PX = 24

export type ScrollMetrics = { scrollTop: number; clientHeight: number; scrollHeight: number }

/** Kaydırma alanı en altta (veya çok yakınında) mı? */
export function isNearBottom({ scrollTop, clientHeight, scrollHeight }: ScrollMetrics): boolean {
  return scrollHeight - (scrollTop + clientHeight) <= STICKY_THRESHOLD_PX
}
