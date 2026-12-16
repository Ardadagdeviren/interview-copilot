import { request } from './http'

export type InterviewStyle = 'friendly' | 'formal' | 'challenging'
export type Voice = 'aura-2-thalia-en' | 'aura-2-andromeda-en' | 'aura-2-apollo-en' | 'aura-2-arcas-en'

export type InterviewerInput = {
  name: string
  title: string
  company: string
  position: string
  company_info: string
  job_posting: string
  notes: string
  style: InterviewStyle
  question_count: number
  voice: Voice
}

export type Interviewer = InterviewerInput & { id: number; created_at: string; updated_at: string }

/** Backend'deki sınırlarla aynı olmalı. */
export const MIN_QUESTIONS = 3
export const MAX_QUESTIONS = 20

export const EMPTY_INTERVIEWER: InterviewerInput = {
  name: '',
  title: '',
  company: '',
  position: '',
  company_info: '',
  job_posting: '',
  notes: '',
  style: 'friendly',
  question_count: 8,
  voice: 'aura-2-thalia-en',
}

const BASE_PATH = '/api/interviewers'

export const interviewersApi = {
  list: () => request<Interviewer[]>(BASE_PATH),
  create: (data: InterviewerInput) =>
    request<Interviewer>(BASE_PATH, { method: 'POST', body: JSON.stringify(data) }),
  update: (id: number, data: InterviewerInput) =>
    request<Interviewer>(`${BASE_PATH}/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  remove: (id: number) => request<null>(`${BASE_PATH}/${id}`, { method: 'DELETE' }),
  duplicate: (id: number) => request<Interviewer>(`${BASE_PATH}/${id}/duplicate`, { method: 'POST' }),
}
