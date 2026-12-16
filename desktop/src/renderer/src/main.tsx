import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { Overlay } from './overlay/Overlay'
import { PracticeScreen } from './practice/PracticeScreen'
import { ProfilesScreen } from './profiles/ProfilesScreen'
import { SettingsScreen } from './settings/SettingsScreen'
import './styles.css'

const ROUTES = {
  overlay: <Overlay />,
  profiles: <ProfilesScreen />,
  settings: <SettingsScreen />,
  practice: <PracticeScreen />,
} as const

const requested = window.location.hash.slice(1)
const route = requested in ROUTES ? (requested as keyof typeof ROUTES) : 'overlay'
document.body.dataset.route = route

const container = document.getElementById('root')
if (!container) throw new Error('Kök eleman bulunamadı')

createRoot(container).render(
  <StrictMode>{ROUTES[route]}</StrictMode>,
)
