import type { ReactNode } from 'react'
import { GENERATE_ANSWER_SHORTCUT_LABEL } from '../../../shared/constants'
import type { PageId } from '../app/pages'
import { GLOBAL_ANSWER_SHORTCUT_LABEL } from '../overlay/answerShortcut'
import { ProfileAvatar } from '../profiles/ProfileAvatar'
import { ANSWER_LEVELS } from '../settings/levels'
import { Icon, type IconName } from '../ui/Icon'
import { PageHeader } from '../ui/PageHeader'
import { type HomeSummary, useHomeSummary } from './useHomeSummary'

type Props = {
  onNavigate: (page: PageId) => void
  onOpenCopilot: () => void
}

/** Kartta en fazla bu kadar profil listelenir; kalanı sayıyla belirtilir. */
const MAX_LISTED_PROFILES = 3

type Tone = 'blue' | 'green' | 'amber'

type Tile = {
  page: PageId
  icon: IconName
  tone: Tone
  title: string
  subtitle: string
  body: ReactNode
  action: string
}

function levelLabel(summary: HomeSummary): string {
  return ANSWER_LEVELS.find((option) => option.value === summary.settings.answer_level)?.label ?? '—'
}

function ProfilesBody({ summary }: { summary: HomeSummary }) {
  if (summary.profiles.length === 0) {
    return <p className="tile__empty">Henüz profil yok. Copilot cevap üretmek için bir profile ihtiyaç duyar.</p>
  }
  const rest = summary.profiles.length - MAX_LISTED_PROFILES
  return (
    <>
      <ul className="tile__profiles">
        {summary.profiles.slice(0, MAX_LISTED_PROFILES).map((profile) => (
          <li key={profile.id} className="tile__profile">
            <ProfileAvatar id={profile.id} name={profile.name} size="sm" />
            <span className="tile__profile-name">{profile.name}</span>
          </li>
        ))}
      </ul>
      {rest > 0 && <p className="tile__more">+{rest} profil daha</p>}
    </>
  )
}

function PracticeBody() {
  return <p className="tile__empty">Sesli bir mülakatçıyla pratik yap, sonunda geri bildirim al.</p>
}

function SettingsBody({ summary }: { summary: HomeSummary }) {
  return (
    <dl className="tile__facts">
      <div className="tile__fact">
        <dt>Cevap seviyesi</dt>
        <dd>{levelLabel(summary)}</dd>
      </div>
      <div className="tile__fact">
        <dt>Cevap modeli</dt>
        <dd>{summary.settings.answer_model}</dd>
      </div>
    </dl>
  )
}

function buildTiles(summary: HomeSummary | null): readonly Tile[] {
  const loading = <p className="tile__empty">Yükleniyor…</p>
  return [
    {
      page: 'profiles',
      icon: 'profile',
      tone: 'blue',
      title: 'Profiller',
      subtitle: summary ? `${summary.profiles.length} profil` : 'Özgeçmiş ve iş bilgilerin',
      body: summary ? <ProfilesBody summary={summary} /> : loading,
      action: 'Profilleri yönet',
    },
    {
      page: 'practice',
      icon: 'practice',
      tone: 'green',
      title: 'Deneme mülakatı',
      subtitle: 'Sesli pratik',
      body: <PracticeBody />,
      action: 'Denemeye geç',
    },
    {
      page: 'settings',
      icon: 'settings',
      tone: 'amber',
      title: 'Ayarlar',
      subtitle: 'Cevap ve model tercihleri',
      body: summary ? <SettingsBody summary={summary} /> : loading,
      action: 'Ayarları değiştir',
    },
  ]
}

function heroStatus(summary: HomeSummary | null): { label: string; isReady: boolean } {
  if (summary === null) return { label: 'Bağlanıyor', isReady: false }
  if (summary.profiles.length === 0) return { label: 'Profil gerekli', isReady: false }
  return { label: 'Hazır', isReady: true }
}

function CopilotHero({ summary, onOpenCopilot }: { summary: HomeSummary | null; onOpenCopilot: () => void }) {
  const status = heroStatus(summary)
  return (
    <section className="hero" aria-labelledby="home-copilot-title">
      <div className="hero__text">
        <span className={`hero__status${status.isReady ? ' hero__status--ready' : ''}`}>{status.label}</span>
        <h2 id="home-copilot-title">Canlı görüşmede Copilot</h2>
        <p>
          Karşı tarafı dinler, Türkçe altyazı ve cevap önerisi gösterir. Pencere görüşme uygulamasının üstünde durur.
        </p>
        <ul className="hero__shortcuts" aria-label="Kısayollar">
          <li>
            <kbd>{GENERATE_ANSWER_SHORTCUT_LABEL}</kbd> cevap üret
          </li>
          <li>
            <kbd>{GLOBAL_ANSWER_SHORTCUT_LABEL}</kbd> başka uygulamadayken
          </li>
        </ul>
      </div>
      <button type="button" className="button button--primary hero__open" onClick={onOpenCopilot}>
        <Icon name="copilot" />
        Copilot'u aç
      </button>
    </section>
  )
}

function TileCard({ tile, onNavigate }: { tile: Tile; onNavigate: (page: PageId) => void }) {
  return (
    <section className={`tile tile--${tile.tone}`} aria-labelledby={`home-tile-${tile.page}`}>
      <header className="tile__header">
        <span className="tile__icon">
          <Icon name={tile.icon} size={20} />
        </span>
        <div className="tile__heading">
          <h2 id={`home-tile-${tile.page}`}>{tile.title}</h2>
          <p>{tile.subtitle}</p>
        </div>
      </header>
      <div className="tile__body">{tile.body}</div>
      <button type="button" className="tile__action" onClick={() => onNavigate(tile.page)}>
        {tile.action}
        <Icon name="arrow" size={16} />
      </button>
    </section>
  )
}

export function HomeScreen({ onNavigate, onOpenCopilot }: Props) {
  const state = useHomeSummary()
  const summary = state.status === 'ready' ? state.summary : null
  const hasNoProfile = summary !== null && summary.profiles.length === 0

  return (
    <div className="page">
      <PageHeader title="Ana sayfa" />
      <div className="home">
        <CopilotHero summary={summary} onOpenCopilot={onOpenCopilot} />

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

        <h3 className="home__section-title">Hazırlık</h3>
        <div className="home__tiles">
          {buildTiles(summary).map((tile) => (
            <TileCard key={tile.page} tile={tile} onNavigate={onNavigate} />
          ))}
        </div>
      </div>
    </div>
  )
}
