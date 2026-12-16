export type CopilotApi = {
  enableLoopbackAudio: () => Promise<void>
  disableLoopbackAudio: () => Promise<void>
  openProfiles: () => Promise<void>
  openSettings: () => Promise<void>
  /** Sesli deneme mülakatı penceresini açar. */
  openPractice: () => Promise<void>
  /** macOS ekran ve sistem sesi kaydı izin ayarlarını açar. */
  openScreenSettings: () => Promise<void>
  quit: () => Promise<void>
  /** Küresel cevap kısayoluna basılınca çağrılır; aboneliği bırakan fonksiyon döner. */
  onGenerateAnswerShortcut: (callback: () => void) => () => void
}

declare global {
  interface Window {
    copilot: CopilotApi
  }
}
