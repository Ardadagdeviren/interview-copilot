import { contextBridge, ipcRenderer } from 'electron'
import { IPC } from '../shared/constants'
import type { CopilotApi } from './api'

const api: CopilotApi = {
  enableLoopbackAudio: () => ipcRenderer.invoke(IPC.enableLoopback),
  disableLoopbackAudio: () => ipcRenderer.invoke(IPC.disableLoopback),
  openCopilot: () => ipcRenderer.invoke(IPC.openCopilot),
  showMain: () => ipcRenderer.invoke(IPC.showMain),
  openScreenSettings: () => ipcRenderer.invoke(IPC.openScreenSettings),
  onGenerateAnswerShortcut: (callback) => {
    const listener = (): void => callback()
    ipcRenderer.on(IPC.generateAnswerShortcut, listener)
    return () => {
      ipcRenderer.removeListener(IPC.generateAnswerShortcut, listener)
    }
  },
}

contextBridge.exposeInMainWorld('copilot', api)
