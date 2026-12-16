import { type ReactNode, useEffect, useState } from 'react'
import { settingsApi, type UserSettings } from '../api/settings'
import { PageHeader } from '../ui/PageHeader'
import { ANSWER_LEVELS, type LevelOption, NATURAL_SPEECH_LEVELS } from './levels'
import { MODEL_OPTIONS, modelLabel } from './modelOptions'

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
      <p className="segmented__hint">{options.find((option) => option.value === value)?.description}</p>
    </>
  )
}

const SETTINGS_HEADER = <PageHeader title="Ayarlar" />

/** Kaydedildi rozeti bu kadar süre görünür kalır. */
const SAVED_BADGE_MS = 2_000

type GroupProps = { title: string; hint?: string; children: ReactNode }

function SettingsGroup({ title, hint, children }: GroupProps) {
  return (
    <section className="settings__group">
      <header className="settings__group-head">
        <h2>{title}</h2>
        {hint && <p>{hint}</p>}
      </header>
      {children}
    </section>
  )
}

type ModelSelectProps = { label: string; value: string; onChange: (value: string) => void }

function ModelSelect({ label, value, onChange }: ModelSelectProps) {
  return (
    <label className="field">
      <span className="field__label">{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {MODEL_OPTIONS.map((model) => (
          <option key={model} value={model}>
            {modelLabel(model)}
          </option>
        ))}
      </select>
    </label>
  )
}

function toMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'İşlem başarısız oldu'
}

export function SettingsScreen() {
  const [settings, setSettings] = useState<UserSettings | null>(null)
  const [isSaved, setIsSaved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!isSaved) return
    const timer = setTimeout(() => setIsSaved(false), SAVED_BADGE_MS)
    return () => clearTimeout(timer)
  }, [isSaved])

  useEffect(() => {
    settingsApi.get().then(setSettings).catch((cause: unknown) => setError(toMessage(cause)))
  }, [])

  const save = async (next: UserSettings): Promise<void> => {
    const previous = settings
    setSettings(next)
    try {
      await settingsApi.update(next)
      setError(null)
      setIsSaved(true)
    } catch (cause) {
      setSettings(previous)
      setIsSaved(false)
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

  return (
    <div className="page">
      {SETTINGS_HEADER}
      <div className="settings">
        <SettingsGroup title="Cevap seviyesi">
          <SegmentedLevel
            label="Cevap seviyesi"
            options={ANSWER_LEVELS}
            value={settings.answer_level}
            onChange={(answer_level) => void save({ ...settings, answer_level })}
          />
        </SettingsGroup>

        <SettingsGroup title="Doğal konuşma" hint={'Copilot\'taki "Doğal konuşma" açıkken geçerli.'}>
          <SegmentedLevel
            label="Doğal konuşma seviyesi"
            options={NATURAL_SPEECH_LEVELS}
            value={settings.natural_speech_level}
            onChange={(natural_speech_level) => void save({ ...settings, natural_speech_level })}
          />
        </SettingsGroup>

        <SettingsGroup title="Modeller" hint="Önerilen model en hızlı başlar; büyükler daha ayrıntılı ama yavaş.">
          <div className="settings__models">
            <ModelSelect
              label="Cevap"
              value={settings.answer_model}
              onChange={(answer_model) => void save({ ...settings, answer_model })}
            />
            <ModelSelect
              label="Çeviri (altyazı)"
              value={settings.translate_model}
              onChange={(translate_model) => void save({ ...settings, translate_model })}
            />
          </div>
        </SettingsGroup>

        {isSaved && (
          <p className="settings__status" role="status">
            Kaydedildi
          </p>
        )}
        {error && (
          <p className="answer__error" role="alert">
            {error}
          </p>
        )}
      </div>
    </div>
  )
}
