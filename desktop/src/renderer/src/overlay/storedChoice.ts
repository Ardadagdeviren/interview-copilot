/** Seçimler (profil, mülakatçı, rol) uygulama yeniden açılınca hatırlanır. */
export function readStoredId(key: string): number | null {
  const stored = Number(localStorage.getItem(key))
  return Number.isInteger(stored) && stored > 0 ? stored : null
}

export function storeId(key: string, id: number | null): void {
  if (id === null) localStorage.removeItem(key)
  else localStorage.setItem(key, String(id))
}
