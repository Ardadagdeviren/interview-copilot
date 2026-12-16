import { request } from './http'

export type AnswerLevel = 'easy' | 'medium' | 'hard'
export type NaturalSpeechLevel = 'light' | 'medium' | 'heavy'

export type UserSettings = {
  answer_model: string
  translate_model: string
  answer_level: AnswerLevel
  natural_speech_level: NaturalSpeechLevel
}

export const settingsApi = {
  get: () => request<UserSettings>('/api/settings'),
  update: (data: UserSettings) =>
    request<UserSettings>('/api/settings', { method: 'PUT', body: JSON.stringify(data) }),
  listModels: () => request<string[]>('/api/models'),
}
