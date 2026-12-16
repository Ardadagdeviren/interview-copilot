import { useEffect, useRef, type MouseEvent } from 'react'
import type { Source } from '../ws/protocol'
import { AudioTestMeters } from './AudioTest'
import type { AudioTestLevels } from './useAudioTest'
import type { SummaryRow } from './startSummary'

type Props = {
  rows: readonly SummaryRow[]
  sources: readonly Source[]
  levels: AudioTestLevels
  onConfirm: () => void
  onCancel: () => void
}

/** Mülakat başlamadan önceki son kontrol: kısa özet ve canlı ses testi. */
export function StartConfirm({ rows, sources, levels, onConfirm, onCancel }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = dialogRef.current
    if (dialog && !dialog.open) dialog.showModal()
    return () => dialog?.close()
  }, [])

  // Pencerenin dışına (arka plana) tıklamak vazgeçmek sayılır.
  const handleBackdropClick = (event: MouseEvent<HTMLDialogElement>): void => {
    if (event.target === event.currentTarget) onCancel()
  }

  return (
    <dialog
      ref={dialogRef}
      className="panel start-confirm"
      aria-labelledby="start-confirm-title"
      onCancel={(event) => {
        event.preventDefault()
        onCancel()
      }}
      onClick={handleBackdropClick}
    >
      <h2 id="start-confirm-title" className="start-confirm__title">
        Mülakat başlasın mı?
      </h2>
      <dl className="start-confirm__rows">
        {rows.map((row) => (
          <div key={row.label} className="start-confirm__row">
            <dt>{row.label}</dt>
            <dd>{row.value}</dd>
          </div>
        ))}
      </dl>
      <AudioTestMeters sources={sources} levels={levels} />
      <div className="start-confirm__actions">
        <button type="button" className="button" onClick={onCancel}>
          Vazgeç
        </button>
        <button type="button" className="button button--primary" autoFocus onClick={onConfirm}>
          Başlat
        </button>
      </div>
    </dialog>
  )
}
