import { useState } from 'react'
import { HomeScreen } from '../home/HomeScreen'
import { PracticeScreen } from '../practice/PracticeScreen'
import { UNSAVED_CHANGES_MESSAGE } from '../profiles/draft'
import { ProfilesScreen } from '../profiles/ProfilesScreen'
import { SettingsScreen } from '../settings/SettingsScreen'
import { Icon } from '../ui/Icon'
import { canLeavePage, createPageGuard } from './pageGuard'
import { HOME_PAGE, PAGES, type PageId } from './pages'
import { PageGuardContext } from './useUnsavedChangesGuard'

const openCopilot = (): void => void window.copilot.openCopilot()

/**
 * Uygulama açılınca gelen pencere: soldaki menüyle sayfalar arasında geçilir.
 * Deneme mülakatı ilk açılıştan sonra gizlenip açık tutulur; başka sayfaya
 * bakarken süren mülakat kopmaz.
 */
export function MainWindow() {
  const [guard] = useState(createPageGuard)
  const [page, setPage] = useState<PageId>(HOME_PAGE)
  const [hasOpenedPractice, setHasOpenedPractice] = useState(false)

  const navigate = (next: PageId): void => {
    if (next === page) return
    if (!canLeavePage(guard, page, () => window.confirm(UNSAVED_CHANGES_MESSAGE))) return
    if (next === 'practice') setHasOpenedPractice(true)
    setPage(next)
  }

  return (
    <PageGuardContext.Provider value={guard}>
      <div className="main">
        <nav className="main__nav" aria-label="Sayfalar">
          <p className="main__brand">
            <span className="main__logo" aria-hidden="true">
              <Icon name="copilot" size={16} />
            </span>
            Interview Copilot
          </p>
          <ul>
            {PAGES.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  className={`main__link${item.id === page ? ' main__link--active' : ''}`}
                  aria-current={item.id === page ? 'page' : undefined}
                  onClick={() => navigate(item.id)}
                >
                  <Icon name={item.icon} />
                  {item.label}
                </button>
              </li>
            ))}
          </ul>
          <button type="button" className="button button--primary main__copilot" onClick={openCopilot}>
            Copilot'u aç
          </button>
        </nav>

        <main className="main__content">
          {page === 'home' && <HomeScreen onNavigate={navigate} onOpenCopilot={openCopilot} />}
          {page === 'profiles' && <ProfilesScreen />}
          {page === 'settings' && <SettingsScreen />}
          {hasOpenedPractice && (
            <div className="main__page" hidden={page !== 'practice'}>
              <PracticeScreen />
            </div>
          )}
        </main>
      </div>
    </PageGuardContext.Provider>
  )
}
