/** Seçili modeller listede yoksa (proxy listeyi veremediyse) yine de seçenek olarak görünür. */
export function buildModelOptions(available: readonly string[], selected: readonly string[]): string[] {
  return [...new Set([...available, ...selected])].sort()
}
