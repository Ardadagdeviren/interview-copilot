import type { BetterPhrase, HireDecision, LanguageIssue, PracticeFeedback } from './protocol'

type Props = { feedback: PracticeFeedback }

const MAX_SCORE = 10
const GOOD_SCORE = 7
const FAIR_SCORE = 5

function scoreTone(score: number): string {
  if (score >= GOOD_SCORE) return 'good'
  if (score >= FAIR_SCORE) return 'fair'
  return 'weak'
}

const HIRE_LABELS: Record<HireDecision, string> = {
  hire: 'İşe alırdım',
  maybe: 'Kararsız kalırdım',
  no_hire: 'İşe almazdım',
}

function HireVerdict({ decision, reason }: { decision: HireDecision; reason: string }) {
  return (
    <section className={`feedback__verdict feedback__verdict--${decision}`}>
      <h3>İşverenin kararı</h3>
      <strong>{HIRE_LABELS[decision]}</strong>
      {reason && <p>{reason}</p>}
    </section>
  )
}

function LanguageSection({
  issues,
  phrases,
}: {
  issues: readonly LanguageIssue[]
  phrases: readonly BetterPhrase[]
}) {
  if (issues.length === 0 && phrases.length === 0) return null
  return (
    <section className="feedback__language">
      <h3>İngilizce</h3>
      {issues.length > 0 && (
        <ul className="feedback__fixes">
          {issues.map((issue, index) => (
            <li key={`${index}-${issue.said}`}>
              <span className="feedback__said">{issue.said}</span>
              <span className="feedback__arrow" aria-hidden="true">→</span>
              <span className="feedback__fixed">{issue.correct}</span>
              <p className="feedback__why">{issue.explanation}</p>
            </li>
          ))}
        </ul>
      )}
      {phrases.length > 0 && (
        <>
          <p className="feedback__label">Daha doğal söyleyişler</p>
          <ul className="feedback__fixes">
            {phrases.map((phrase, index) => (
              <li key={`${index}-${phrase.said}`}>
                <span className="feedback__said feedback__said--plain">{phrase.said}</span>
                <span className="feedback__arrow" aria-hidden="true">→</span>
                <span className="feedback__fixed">{phrase.better}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}

function PointList({ title, items, tone }: { title: string; items: readonly string[]; tone: string }) {
  if (items.length === 0) return null
  return (
    <section className={`feedback__points feedback__points--${tone}`}>
      <h3>{title}</h3>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </section>
  )
}

export function FeedbackReport({ feedback }: Props) {
  const tone = scoreTone(feedback.overall_score)
  return (
    <article className="feedback">
      <header className="feedback__head">
        <div className={`feedback__score feedback__score--${tone}`} aria-label={`Puan: ${feedback.overall_score} / ${MAX_SCORE}`}>
          <strong>{feedback.overall_score}</strong>
          <span>/ {MAX_SCORE}</span>
        </div>
        <p className="feedback__summary">{feedback.summary}</p>
      </header>

      <HireVerdict decision={feedback.hire_decision} reason={feedback.hire_reason} />

      <div className="feedback__columns">
        <PointList title="İyi yaptıkların" items={feedback.strengths} tone="good" />
        <PointList title="Geliştirebileceklerin" items={feedback.improvements} tone="fair" />
      </div>

      <LanguageSection issues={feedback.language_issues} phrases={feedback.better_phrases} />

      {feedback.answers.length > 0 && (
        <section className="feedback__answers">
          <h3>Cevap cevap</h3>
          {feedback.answers.map((item, index) => (
            <details key={`${index}-${item.question}`} className="feedback__answer" open={index === 0}>
              <summary>{item.question}</summary>
              <p className="feedback__label">Senin cevabın</p>
              <p className="feedback__quote">{item.answer}</p>
              <p className="feedback__comment">{item.comment}</p>
              <p className="feedback__label">Daha güçlü bir cevap</p>
              <p className="feedback__better">{item.better_answer}</p>
            </details>
          ))}
        </section>
      )}
    </article>
  )
}
