import type { Source } from '../ws/protocol'
import type { AudioTestLevels } from './useAudioTest'

const LABELS: Record<Source, string> = { mic: 'Mikrofon', system: 'Sistem' }

type ButtonProps = { isActive: boolean; onToggle: () => void }

export function AudioTestButton({ isActive, onToggle }: ButtonProps) {
  return (
    <button
      type="button"
      className="button button--toggle"
      aria-pressed={isActive}
      title="Seçili kaynakların ses seviyesini canlı göster"
      onClick={onToggle}
    >
      {isActive ? 'Testi bitir' : 'Ses testi'}
    </button>
  )
}

type MetersProps = { sources: readonly Source[]; levels: AudioTestLevels }

export function AudioTestMeters({ sources, levels }: MetersProps) {
  return (
    <div className="audio-test__meters">
      {sources.map((source) => {
        const current = levels[source]
        const percent = Math.round((current?.level ?? 0) * 100)
        return (
          <div key={source} className="audio-test__row" title={current?.error ?? undefined}>
            <span className="audio-test__label">{LABELS[source]}</span>
            {current?.error ? (
              <span className="answer__error">açılamadı</span>
            ) : (
              <span
                className="audio-test__bar"
                role="meter"
                aria-label={`${LABELS[source]} ses seviyesi`}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={percent}
              >
                <span className="audio-test__fill" style={{ transform: `scaleX(${percent / 100})` }} />
              </span>
            )}
          </div>
        )
      })}
    </div>
  )
}
