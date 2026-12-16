import { contextBridge, ipcRenderer } from 'electron'
import { IPC } from '../shared/constants'
import type { CopilotApi } from './api'

const api: CopilotApi = {
  enableLoopbackAudio: () => ipcRenderer.invoke(IPC.enableLoopback),
  disableLoopbackAudio: () => ipcRenderer.invoke(IPC.disableLoopback),
  openProfiles: () => ipcRenderer.invoke(IPC.openProfiles),
  openSettings: () => ipcRenderer.invoke(IPC.openSettings),
  openPractice: () => ipcRenderer.invoke(IPC.openPractice),
  openScreenSettings: () => ipcRenderer.invoke(IPC.openScreenSettings),
  quit: () => ipcRenderer.invoke(IPC.quit),
  onGenerateAnswerShortcut: (callback) => {
    const listener = (): void => callback()
    ipcRenderer.on(IPC.generateAnswerShortcut, listener)
    return () => {
      ipcRenderer.removeListener(IPC.generateAnswerShortcut, listener)
    }
  },
}

contextBridge.exposeInMainWorld('copilot', api)
