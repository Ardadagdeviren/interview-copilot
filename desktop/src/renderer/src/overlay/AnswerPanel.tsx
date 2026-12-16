import { useState } from 'react'
import { GENERATE_ANSWER_SHORTCUT_LABEL } from '../../../shared/constants'
import { GLOBAL_ANSWER_SHORTCUT_LABEL } from './answerShortcut'
import { AnswerLevelPicker } from './AnswerLevelPicker'
import { MAX_FONT_SIZE, MIN_FONT_SIZE, useAnswerFontSize } from './fontSize'
import type { SessionRole } from '../ws/protocol'
import type { Answer } from './sessionReducer'
import type { AnswerLevelControl } from './useAnswerLevel'

export type AnswerToggle = { label: string; title: string; isOn: boolean; onToggle: () => void }

type Props = {
  answer: Answer | null
  history: readonly Answer[]
  isLive: boolean
  /** Mülakatçı rolünde panel, kullanıcının adaya okuyacağı cümleyi gösterir. */
  role: SessionRole
  isAutoAnswer: boolean
  toggles: readonly AnswerToggle[]
  answerLevel: AnswerLevelControl
  onGenerate: () => void
}

type HistoryView = { answerId: number | null; offset: number }

type PanelText = { label: string; noun: string; waiting: string; generate: string }

const INTERVIEWER_TEXT: PanelText = {
  label: 'Söyleyeceğin cümle',
  noun: 'cümle',
  waiting: 'Cümle hazırlanıyor…',
  generate: 'Sonraki cümle',
}

function panelText(role: SessionRole, hasAnswer: boolean): PanelText {
  if (role === 'interviewer') return INTERVIEWER_TEXT
  return {
    label: 'Cevap önerisi',
    noun: 'cevap',
    waiting: 'Cevap hazırlanıyor…',
    generate: hasAnswer ? 'Yeniden üret' : 'Cevap üret',
  }
}

function placeholder(role: SessionRole, isAutoAnswer: boolean): string {
  if (role === 'interviewer') {
    return 'Mülakatı başlatınca açılış cümlen burada belirir. Adayın cevabı bitince sıradaki cümle kendiliğinden gelir.'
  }
  return isAutoAnswer
    ? 'Otomatik cevap açık: soru bitince cevap kendiliğinden gelir.'
    : `Soru bitince ${GENERATE_ANSWER_SHORTCUT_LABEL} (başka uygulamadayken ${GLOBAL_ANSWER_SHORTCUT_LABEL}) ile cevap önerisi al.`
}

export function AnswerPanel({
  answer: latest,
  history,
  isLive,
  role,
  isAutoAnswer,
  toggles,
  answerLevel,
  onGenerate,
}: Props) {
  // Yeni cevap gelince görünüm kendiliğinden en güncele döner.
  const [view, setView] = useState<HistoryView>({ answerId: null, offset: 0 })
  const latestId = latest?.id ?? null
  const offset = view.answerId === latestId ? Math.min(view.offset, history.length) : 0
  const answer = offset === 0 ? latest : history[history.length - offset]
  const total = history.length + (latest ? 1 : 0)
  const showOffset = (next: number): void => setView({ answerId: latestId, offset: next })

  const [fontSize, stepFontSize] = useAnswerFontSize()
  const fullText = answer?.text.trim() ?? ''
  const isStreaming = answer?.status === 'streaming'
  const text = panelText(role, latest !== null)
  const isInterviewerRole = role === 'interviewer'

  return (
    <section className="panel answer" aria-label={text.label}>
      <div className="answer__toolbar">
        {history.length > 0 && (
          <nav className="answer__history" aria-label={`Önceki ${text.noun}ler`}>
            <button
              type="button"
              className="button button--icon"
              aria-label={`Önceki ${text.noun}`}
              disabled={offset >= history.length}
              onClick={() => showOffset(offset + 1)}
            >
              ◀
            </button>
            <span className="answer__position">
              {offset === 0 ? `Son ${text.noun}` : `Önceki ${text.noun}`} · {total - offset}/{total}
            </span>
            <button
              type="button"
              className="button button--icon"
              aria-label={`Sonraki ${text.noun}`}
              disabled={offset === 0}
              onClick={() => showOffset(offset - 1)}
            >
              ▶
            </button>
          </nav>
        )}
        <div className="answer__font" role="group" aria-label="Yazı boyutu">
          <button
            type="button"
            className="button button--icon"
            aria-label="Yazıyı küçült"
            disabled={fontSize <= MIN_FONT_SIZE}
            onClick={() => stepFontSize(-1)}
          >
            A−
          </button>
          <button
            type="button"
            className="button button--icon"
            aria-label="Yazıyı büyüt"
            disabled={fontSize >= MAX_FONT_SIZE}
            onClick={() => stepFontSize(1)}
          >
            A+
          </button>
        </div>
      </div>
      <div className="answer__body" style={{ fontSize }}>
        {!answer && <p className="placeholder">{placeholder(role, isAutoAnswer)}</p>}
        {isStreaming && answer.text === '' && <p className="placeholder">{text.waiting}</p>}
        {fullText && <p className="answer__full">{fullText}</p>}
        {answer?.translation && <p className="answer__translation">{answer.translation}</p>}
        {answer?.isClosing && (
          <p className="answer__closing">Mülakat bitti. Bu cümleden sonra "Bitir"e basabilirsin.</p>
        )}
        {answer?.status === 'error' && <p className="answer__error">{answer.error}</p>}
      </div>
      {!isInterviewerRole && (
        <>
          {answerLevel.error && <p className="answer__error">{answerLevel.error}</p>}
          <div className="answer__settings">
            <AnswerLevelPicker {...answerLevel} />
            {toggles.map((toggle) => (
              <button
                key={toggle.label}
                type="button"
                className="button button--toggle"
                aria-pressed={toggle.isOn}
                title={toggle.title}
                onClick={toggle.onToggle}
              >
                {toggle.isOn ? '✓ ' : ''}
                {toggle.label}
              </button>
            ))}
          </div>
        </>
      )}
      <button type="button" className="button button--primary answer__generate" disabled={!isLive} onClick={onGenerate}>
        {text.generate} <kbd title={`Başka uygulamadayken: ${GLOBAL_ANSWER_SHORTCUT_LABEL}`}>{GENERATE_ANSWER_SHORTCUT_LABEL}</kbd>
      </button>
    </section>
  )
}
