/** Önerilen model; backend'deki RECOMMENDED_MODEL ile aynı olmalı (backend/app/config.py). */
export const RECOMMENDED_MODEL = 'claude-haiku-5-5'
const RECOMMENDED_SUFFIX = ' (önerilen)'

/** Ayarlarda seçilebilen modeller; önerilen model en başta. */
export const MODEL_OPTIONS: readonly string[] = [RECOMMENDED_MODEL, 'claude-sonnet-5-5', 'claude-opus-5-5']

/** Açılır listede gösterilecek ad; önerilen model işaretlenir. */
export function modelLabel(model: string): string {
  return model === RECOMMENDED_MODEL ? `${model}${RECOMMENDED_SUFFIX}` : model
}
