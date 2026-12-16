import type { Source } from '../ws/protocol'
import type { SourceStatus } from './sessionReducer'

const LABELS: Record<Source, string> = { mic: 'Mikrofon', system: 'Sistem' }
const STATUS_TEXT: Record<SourceStatus, string> = {
  off: 'kapalı',
  listening: 'dinleniyor',
  lost: 'koptu',
}

export function SourceIndicator({ sources }: { sources: Record<Source, SourceStatus> }) {
  return (
    <div className="sources">
      {(Object.keys(LABELS) as Source[]).map((source) => (
        <span
          key={source}
          className={`source source--${sources[source]}`}
          title={`${LABELS[source]}: ${STATUS_TEXT[sources[source]]}`}
        >
          <span className="source__dot" aria-hidden="true" />
          {LABELS[source]}
          {sources[source] === 'lost' && <span className="source__flag">koptu</span>}
        </span>
      ))}
    </div>
  )
}
