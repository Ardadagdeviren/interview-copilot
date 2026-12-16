/**
 * Ses yakalama açılırken (await sırasında) oturumun hâlâ geçerli olup olmadığını izler.
 *
 * Kullanıcı "Bitir"e basar, soket kopar, bileşen kapanır ya da ikinci bir başlatma
 * gelirse bekleyen başlatma bayatlar; geç açılan mikrofon hemen kapatılmalıdır.
 */
export type StartGuard = {
  /** Yeni bir başlatma açar; önceki bekleyen başlatmayı geçersiz kılar. */
  begin: () => number
  /** Bekleyen başlatmayı geçersiz kılar (durdurma, kopma, unmount). */
  invalidate: () => void
  isCurrent: (token: number) => boolean
}

export function createStartGuard(): StartGuard {
  let current = 0
  return {
    begin: () => {
      current += 1
      return current
    },
    invalidate: () => {
      current += 1
    },
    isCurrent: (token) => token === current,
  }
}
