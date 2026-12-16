import type { ReactNode } from 'react'
import { GENERATE_ANSWER_SHORTCUT_LABEL } from '../../../shared/constants'
import type { PageId } from '../app/pages'
import { GLOBAL_ANSWER_SHORTCUT_LABEL } from '../overlay/answerShortcut'
import { ProfileAvatar } from '../profiles/ProfileAvatar'
import { ANSWER_LEVELS } from '../settings/levels'
import { PageHeader } from '../ui/PageHeader'
import { type HomeSummary, useHomeSummary } from './useHomeSummary'

type Props = {
  onNavigate: (page: PageId) => void
  onOpenCopilot: () => void
}

/** Kartta en fazla bu kadar profil listelenir; kalanı sayıyla belirtilir. */
const MAX_LISTED_PROFILES = 3

type ShortcutCard = { page: PageId; title: string; detail: ReactNode; action: string }

function levelLabel(summary: HomeSummary): string {
  return ANSWER_LEVELS.find((option) => option.value === summary.settings.answer_level)?.label ?? '—'
}

function profileDetail(summary: HomeSummary): ReactNode {
  const count = summary.profiles.length
  if (count === 0) return 'Henüz profil yok. Copilot cevap üretmek için bir profile ihtiyaç duyar.'
  const rest = count - MAX_LISTED_PROFILES
  return (
    <>
      <span className="home__profile-count">{count} profil</span>
      <ul className="home__profiles">
        {summary.profiles.slice(0, MAX_LISTED_PROFILES).map((profile) => (
          <li key={profile.id} className="home__profile">
            <ProfileAvatar id={profile.id} name={profile.name} size="sm" />
            <span className="home__profile-name">{profile.name}</span>
          </li>
        ))}
      </ul>
      {rest > 0 && <span className="home__profile-more">+{rest} profil daha</span>}
    </>
  )
}

function buildCards(summary: HomeSummary | null): readonly ShortcutCard[] {
  return [
    {
      page: 'profiles',
      title: 'Profiller',
      detail: summary ? profileDetail(summary) : 'Özgeçmiş ve iş bilgilerin.',
      action: 'Profilleri yönet',
    },
    {
      page: 'practice',
      title: 'Deneme mülakatı',
      detail: summary
        ? `${summary.interviewerCount} mülakatçı hazır. Sesli bir mülakatçıyla pratik yap.`
        : 'Sesli bir mülakatçıyla pratik yap.',
      action: 'Denemeye geç',
    },
    {
      page: 'settings',
      title: 'Ayarlar',
      detail: summary
        ? `Cevap seviyesi: ${levelLabel(summary)} · Model: ${summary.settings.answer_model}`
        : 'Cevap seviyesi ve modeller.',
      action: 'Ayarları aç',
    },
  ]
}

export function HomeScreen({ onNavigate, onOpenCopilot }: Props) {
  const state = useHomeSummary()
  const summary = state.status === 'ready' ? state.summary : null
  const hasNoProfile = summary !== null && summary.profiles.length === 0

  return (
    <div className="page">
      <PageHeader title="Ana sayfa" description="Mülakata hazırlan, pratik yap ve Copilot'u buradan aç." />
      <div className="home">
        <section className="home__copilot" aria-labelledby="home-copilot-title">
          <div className="home__copilot-text">
            <h2 id="home-copilot-title">Copilot</h2>
            <p>
              Görüşme sırasında karşı tarafı dinler, Türkçe altyazı ve cevap önerisi gösterir. Pencere, görüşme
              uygulamasının üstünde durur.
            </p>
            <p className="home__shortcuts">
              Cevap üretmek için <kbd>{GENERATE_ANSWER_SHORTCUT_LABEL}</kbd>, başka uygulamadayken{' '}
              <kbd>{GLOBAL_ANSWER_SHORTCUT_LABEL}</kbd>
            </p>
          </div>
          <button type="button" className="button button--primary home__open" onClick={onOpenCopilot}>
            Copilot'u aç
          </button>
        </section>

        {state.status === 'loading' && <p className="placeholder">Backend'e bağlanılıyor…</p>}
        {state.status === 'error' && (
          <p className="notice" role="status">
            {state.message}. Yeniden deneniyor…
          </p>
        )}
        {hasNoProfile && (
          <p className="notice" role="status">
            Copilot'u kullanmadan önce bir profil oluştur.
            <button type="button" className="button" onClick={() => onNavigate('profiles')}>
              Profil oluştur
            </button>
          </p>
        )}

        <div className="home__cards">
          {buildCards(summary).map((card) => (
            <section key={card.page} className="home__card" aria-labelledby={`home-card-${card.page}`}>
              <h2 id={`home-card-${card.page}`}>{card.title}</h2>
              <div className="home__card-detail">{card.detail}</div>
              <button type="button" className="button" onClick={() => onNavigate(card.page)}>
                {card.action}
              </button>
            </section>
          ))}
        </div>
      </div>
    </div>
  )
}
