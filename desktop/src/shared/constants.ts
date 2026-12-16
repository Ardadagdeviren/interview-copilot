export const BACKEND_HOST = '127.0.0.1'
// Sık kullanılan geliştirme portlarından (8000, 8080, 8765...) uzak tutulur.
export const BACKEND_PORT = 47615
/** Backend sağlık yanıtında kendini bu adla tanıtır. */
export const BACKEND_SERVICE_NAME = 'interview-copilot'
export const BACKEND_HTTP_URL = `http://${BACKEND_HOST}:${BACKEND_PORT}`
export const BACKEND_WS_URL = `ws://${BACKEND_HOST}:${BACKEND_PORT}/ws`
export const BACKEND_PRACTICE_WS_URL = `${BACKEND_WS_URL}/practice`

export const GENERATE_ANSWER_SHORTCUT_LABEL = 'Space'
/** Overlay odakta değilken de çalışan küresel kısayol. */
export const GLOBAL_ANSWER_SHORTCUT = 'CommandOrControl+Shift+Space'

export const IPC = {
  enableLoopback: 'enable-loopback-audio',
  disableLoopback: 'disable-loopback-audio',
  openProfiles: 'window:open-profiles',
  openSettings: 'window:open-settings',
  openPractice: 'window:open-practice',
  openScreenSettings: 'permissions:open-screen-settings',
  quit: 'app:quit',
  generateAnswerShortcut: 'shortcut:generate-answer',
} as const
