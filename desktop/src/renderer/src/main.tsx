import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { MainWindow } from './app/MainWindow'
import { Overlay } from './overlay/Overlay'
import './styles.css'
import './app/app.css'

const ROUTES = {
  main: <MainWindow />,
  overlay: <Overlay />,
} as const

const requested = window.location.hash.slice(1)
const route = requested in ROUTES ? (requested as keyof typeof ROUTES) : 'main'
document.body.dataset.route = route

const container = document.getElementById('root')
if (!container) throw new Error('Kök eleman bulunamadı')

createRoot(container).render(
  <StrictMode>{ROUTES[route]}</StrictMode>,
)
