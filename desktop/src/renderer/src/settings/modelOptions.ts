/** Önerilen model; backend'deki RECOMMENDED_MODEL ile aynı olmalı (backend/app/config.py). */
export const RECOMMENDED_MODEL = 'claude-haiku-5-5'
const RECOMMENDED_SUFFIX = ' (önerilen)'

/**
 * Seçili modeller listede yoksa (proxy listeyi veremediyse) yine de seçenek olarak görünür.
 * Önerilen model listedeyse en başta durur, kalanlar alfabetik sıralanır.
 */
export function buildModelOptions(available: readonly string[], selected: readonly string[]): string[] {
  const sorted = [...new Set([...available, ...selected])].sort()
  if (!sorted.includes(RECOMMENDED_MODEL)) return sorted
  return [RECOMMENDED_MODEL, ...sorted.filter((model) => model !== RECOMMENDED_MODEL)]
}

/** Açılır listede gösterilecek ad; önerilen model işaretlenir. */
export function modelLabel(model: string): string {
  return model === RECOMMENDED_MODEL ? `${model}${RECOMMENDED_SUFFIX}` : model
}
