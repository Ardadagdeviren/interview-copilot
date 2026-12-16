import { useEffect, useState } from 'react'
import { settingsApi, type UserSettings } from '../api/settings'
import { PageHeader } from '../ui/PageHeader'
import { ANSWER_LEVELS, type LevelOption, NATURAL_SPEECH_LEVELS } from './levels'
import { buildModelOptions, modelLabel, RECOMMENDED_MODEL } from './modelOptions'

type SegmentedProps<T extends string> = {
  label: string
  options: ReadonlyArray<LevelOption<T>>
  value: T
  onChange: (value: T) => void
}

function SegmentedLevel<T extends string>({ label, options, value, onChange }: SegmentedProps<T>) {
  return (
    <>
      <div className="segmented" role="radiogroup" aria-label={label}>
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={value === option.value}
            className={`segmented__item${value === option.value ? ' segmented__item--active' : ''}`}
            onClick={() => onChange(option.value)}
          >
            {option.label}
          </button>
        ))}
      </div>
      <p className="placeholder">{options.find((option) => option.value === value)?.description}</p>
    </>
  )
}

const SETTINGS_HEADER = (
  <PageHeader title="Ayarlar" description="Cevapların uzunluğu, doğal konuşma ve kullanılan modeller." />
)

function toMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'İşlem başarısız oldu'
}

export function SettingsScreen() {
  const [settings, setSettings] = useState<UserSettings | null>(null)
  const [models, setModels] = useState<readonly string[]>([])
  const [status, setStatus] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    settingsApi.get().then(setSettings).catch((cause: unknown) => setError(toMessage(cause)))
    settingsApi.listModels().then(setModels).catch((cause: unknown) => setError(toMessage(cause)))
  }, [])

  const save = async (next: UserSettings): Promise<void> => {
    const previous = settings
    setSettings(next)
    try {
      await settingsApi.update(next)
      setError(null)
      setStatus('Kaydedildi. Sonraki cevaptan itibaren geçerli.')
    } catch (cause) {
      setSettings(previous)
      setStatus(null)
      setError(toMessage(cause))
    }
  }

  if (!settings) {
    return (
      <div className="page">
        {SETTINGS_HEADER}
        <div className="settings">{error ? <p className="answer__error">{error}</p> : <p className="placeholder">Yükleniyor…</p>}</div>
      </div>
    )
  }

  const modelOptions = buildModelOptions(models, [settings.answer_model, settings.translate_model])

  return (
    <div className="page">
      {SETTINGS_HEADER}
      <div className="settings">

      <fieldset className="settings__group">
        <legend>Cevap seviyesi</legend>
        <SegmentedLevel
          label="Cevap seviyesi"
          options={ANSWER_LEVELS}
          value={settings.answer_level}
          onChange={(answer_level) => void save({ ...settings, answer_level })}
        />
      </fieldset>

      <fieldset className="settings__group">
        <legend>Doğal konuşma seviyesi</legend>
        <SegmentedLevel
          label="Doğal konuşma seviyesi"
          options={NATURAL_SPEECH_LEVELS}
          value={settings.natural_speech_level}
          onChange={(natural_speech_level) => void save({ ...settings, natural_speech_level })}
        />
        <p className="placeholder">Mülakat ekranındaki "Doğal konuşma" düğmesi açıkken geçerli olur.</p>
      </fieldset>

      <fieldset className="settings__group">
        <legend>Modeller</legend>
        <label className="field">
          <span className="field__label">Cevap modeli</span>
          <select value={settings.answer_model} onChange={(event) => void save({ ...settings, answer_model: event.target.value })}>
            {modelOptions.map((model) => (
              <option key={model} value={model}>
                {modelLabel(model)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field__label">Çeviri modeli (altyazı)</span>
          <select value={settings.translate_model} onChange={(event) => void save({ ...settings, translate_model: event.target.value })}>
            {modelOptions.map((model) => (
              <option key={model} value={model}>
                {modelLabel(model)}
              </option>
            ))}
          </select>
        </label>
        {models.length === 0 && <p className="placeholder">Model listesi proxy'den alınamadı; yalnızca seçili modeller gösteriliyor.</p>}
        <p className="placeholder">Önerilen model ({RECOMMENDED_MODEL}) hızlı başlar ve iki iş için de yeterlidir. Büyük modeller daha ayrıntılı cevap verir ama daha geç başlar.</p>
      </fieldset>

      {status && <p className="settings__status" role="status">{status}</p>}
      {error && <p className="answer__error" role="alert">{error}</p>}
      </div>
    </div>
  )
}
