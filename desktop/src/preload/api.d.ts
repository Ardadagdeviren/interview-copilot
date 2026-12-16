export type CopilotApi = {
  enableLoopbackAudio: () => Promise<void>
  disableLoopbackAudio: () => Promise<void>
  /** Copilot penceresini açar; açıksa öne getirir. */
  openCopilot: () => Promise<void>
  /** Ana pencereyi öne getirir; kapanmışsa yeniden açar. */
  showMain: () => Promise<void>
  /** macOS ekran ve sistem sesi kaydı izin ayarlarını açar. */
  openScreenSettings: () => Promise<void>
  /** Küresel cevap kısayoluna basılınca çağrılır; aboneliği bırakan fonksiyon döner. */
  onGenerateAnswerShortcut: (callback: () => void) => () => void
}

declare global {
  interface Window {
    copilot: CopilotApi
  }
}
